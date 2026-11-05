import re
from functools import lru_cache

import torch
from transformers import (
    AutoModelForSeq2SeqLM,
    AutoTokenizer
)


MODEL_NAME = "google/flan-t5-small"
MAX_INPUT_TOKENS = 512
MAX_OUTPUT_TOKENS = 160


@lru_cache(maxsize=1)
def get_model_components():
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
    Compatibility helper used for model readiness checks.
    """
    return get_model_components()


def build_prompt(
    incident,
    log_context
):
    return f"""
You are a Site Reliability Engineer performing
root cause analysis.

Incident service:
{incident.service}

Incident severity:
{incident.severity}

Preliminary root cause:
{incident.root_cause}

Related system logs:
{log_context}

Return exactly three lines:

ROOT_CAUSE: one concise probable root cause
RECOMMENDATION: one specific remediation action
CONFIDENCE: a decimal number between 0 and 1

Do not include markdown or additional commentary.
""".strip()


def extract_field(
    text,
    field_name
):
    pattern = rf"{field_name}:\s*(.+)"

    match = re.search(
        pattern,
        text,
        flags=re.IGNORECASE
    )

    if match is None:
        raise ValueError(
            f"Missing {field_name} in model response"
        )

    return match.group(1).strip()


def parse_confidence(text):
    raw_value = extract_field(
        text,
        "CONFIDENCE"
    )

    match = re.search(
        r"\b(?:0(?:\.\d+)?|1(?:\.0+)?)\b",
        raw_value
    )

    if match is None:
        raise ValueError(
            "Invalid confidence value"
        )

    confidence = float(match.group(0))

    return max(
        0.0,
        min(1.0, confidence)
    )


def generate_text(prompt):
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


def generate_huggingface_rca(
    incident,
    log_context
):
    prompt = build_prompt(
        incident,
        log_context
    )

    generated_text = generate_text(
        prompt
    )

    return {
        "root_cause": extract_field(
            generated_text,
            "ROOT_CAUSE"
        ),
        "recommendation": extract_field(
            generated_text,
            "RECOMMENDATION"
        ),
        "confidence_score": parse_confidence(
            generated_text
        ),
        "model_name": MODEL_NAME,
        "raw_output": generated_text
    }