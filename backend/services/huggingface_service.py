import logging
import os
from functools import lru_cache

import torch
from transformers import (
    AutoModelForSeq2SeqLM,
    AutoTokenizer
)


logger = logging.getLogger(__name__)

MODEL_NAME = "google/flan-t5-small"

MAX_INPUT_TOKENS = 512
MAX_OUTPUT_TOKENS = 100


def should_use_huggingface_rca():
    """Return True only when the optional AI model is explicitly enabled."""
    value = os.getenv("USE_HUGGINGFACE_RCA", "").strip().lower()
    return value in {"1", "true", "yes", "on"}


@lru_cache(maxsize=1)
def get_model_components():
    """
    Load and cache the tokenizer and model.

    The model is loaded only once per application process.
    """

    tokenizer = AutoTokenizer.from_pretrained(
        MODEL_NAME
    )

    model = AutoModelForSeq2SeqLM.from_pretrained(
        MODEL_NAME
    )

    device = torch.device(
        "cuda"
        if torch.cuda.is_available()
        else "cpu"
    )

    model.to(device)
    model.eval()

    return tokenizer, model, device


def get_generator():
    """
    Compatibility helper used by model-readiness checks.
    """

    if not should_use_huggingface_rca():
        raise RuntimeError(
            "Hugging Face RCA is disabled. Set USE_HUGGINGFACE_RCA=true to enable it."
        )

    return get_model_components()


def generate_text(prompt):
    """
    Generate one deterministic response from FLAN-T5.
    """

    if not should_use_huggingface_rca():
        raise RuntimeError(
            "Hugging Face RCA is disabled by configuration. "
            "Set USE_HUGGINGFACE_RCA=true to enable it."
        )

    tokenizer, model, device = (
        get_model_components()
    )

    encoded_inputs = tokenizer(
        prompt,
        return_tensors="pt",
        truncation=True,
        max_length=MAX_INPUT_TOKENS
    )

    encoded_inputs = {
        key: value.to(device)
        for key, value in encoded_inputs.items()
    }

    with torch.inference_mode():
        generated_tokens = model.generate(
            **encoded_inputs,
            max_new_tokens=MAX_OUTPUT_TOKENS,
            do_sample=False,
            num_beams=2,
            early_stopping=True
        )

    generated_text = tokenizer.decode(
        generated_tokens[0],
        skip_special_tokens=True
    )

    return generated_text.strip()


def build_root_cause_prompt(
    incident,
    log_context
):
    return f"""
Determine the underlying technical cause of this incident.

Service: {incident.service_name}
Severity: {incident.severity}
Preliminary finding: {incident.root_cause}

System logs:
{log_context}

Respond with one sentence describing only the underlying
technical failure. Do not repeat the service name, severity,
HTTP status, prompt instructions, or the words good answer
or bad answer.
""".strip()

def build_recommendation_prompt(
    incident,
    log_context,
    root_cause
):
    return f"""
Provide one corrective action for this production incident.

Service: {incident.service_name}
Root cause: {root_cause}

System logs:
{log_context}

Respond with one sentence containing only a specific technical
remediation. Do not repeat the service name, severity, root
cause heading, prompt instructions, or input text.
""".strip()

def clean_generated_text(text):
    """
    Remove unnecessary whitespace from model output.
    """

    if text is None:
        return ""

    return " ".join(
        str(text).strip().split()
    )


def validate_generated_result(
    root_cause,
    recommendation
):
    invalid_phrases = [
        "bad answer",
        "good answer",
        "service:",
        "severity:",
        "root cause:",
        "system logs:",
        "http 500 is exhausted",
        "not enough information",
        "unknown"
    ]

    normalized_cause = (
        root_cause.strip().lower()
    )

    normalized_recommendation = (
        recommendation.strip().lower()
    )

    if not normalized_cause:
        raise ValueError(
            "Hugging Face returned an empty root cause"
        )

    if not normalized_recommendation:
        raise ValueError(
            "Hugging Face returned an empty recommendation"
        )

    if len(normalized_cause.split()) < 5:
        raise ValueError(
            "Hugging Face returned an incomplete root cause"
        )

    if len(
        normalized_recommendation.split()
    ) < 5:
        raise ValueError(
            "Hugging Face returned an incomplete recommendation"
        )

    for phrase in invalid_phrases:
        if phrase in normalized_cause:
            raise ValueError(
                "Hugging Face returned an invalid "
                f"root cause: {root_cause}"
            )

        if phrase in normalized_recommendation:
            raise ValueError(
                "Hugging Face returned an invalid "
                f"recommendation: {recommendation}"
            )


def generate_huggingface_rca(
    incident,
    log_context
):
    """
    Generate an RCA using two separate model calls.

    The first call determines the most probable root cause.
    The second call generates a remediation recommendation
    using the generated root cause as additional context.
    """

    if not should_use_huggingface_rca():
        raise RuntimeError(
            "Hugging Face RCA is disabled; falling back to the rule-based analyzer."
        )

    root_cause_prompt = build_root_cause_prompt(
        incident,
        log_context
    )

    root_cause = generate_text(
        root_cause_prompt
    )

    root_cause = clean_generated_text(
        root_cause
    )

    recommendation_prompt = (
        build_recommendation_prompt(
            incident,
            log_context,
            root_cause
        )
    )

    recommendation = generate_text(
        recommendation_prompt
    )

    recommendation = clean_generated_text(
        recommendation
    )

    print("\n" + "=" * 70)
    print("HUGGING FACE ROOT CAUSE")
    print("=" * 70)
    print(root_cause)

    print("\nHUGGING FACE RECOMMENDATION")
    print("=" * 70)
    print(recommendation)
    print("=" * 70 + "\n")

    validate_generated_result(
        root_cause,
        recommendation
    )

    return {
        "root_cause": root_cause,
        "recommendation": recommendation,
        "confidence_score": 0.75,
        "model_name": MODEL_NAME
    }