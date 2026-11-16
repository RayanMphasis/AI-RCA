import logging
import os
from functools import lru_cache

import torch
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer
)


logger = logging.getLogger(__name__)

MODEL_NAME = "Qwen/Qwen2.5-0.5B-Instruct"
MAX_INPUT_TOKENS = 512
MAX_OUTPUT_TOKENS = 200


@lru_cache(maxsize=1)
def get_model_components():
    """
    Load and cache the tokenizer and model.

    The model is loaded only once per application process.
    """
    print(f"Loading model: {MODEL_NAME}")
    tokenizer = AutoTokenizer.from_pretrained(
        MODEL_NAME
    )

    model = AutoModelForCausalLM.from_pretrained(
    MODEL_NAME,
    torch_dtype="auto"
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
    Generate one deterministic response from Qwen.
    """

    if not should_use_huggingface_rca():
        raise RuntimeError(
            "Hugging Face RCA is disabled by configuration. "
            "Set USE_HUGGINGFACE_RCA=true to enable it."
        )

    tokenizer, model, device = get_model_components()

    messages = [
        {
            "role": "system",
            "content": (
                """You are a Senior Site Reliability Engineer with expertise in:
                - Kubernetes
                - Docker
                - MySQL
                - PostgreSQL
                - Redis
                - NGINX
                - Microservices
                - Cloud Infrastructure
                - Observability
                - Production Incident Management
                Generate concise, technically accurate RCAs.
                Never repeat the prompt.
                Never explain your reasoning."""
            )
        },
        {
            "role": "user",
            "content": prompt
        }
    ]

    text = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True
    )

    encoded_inputs = tokenizer(
        text,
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
            pad_token_id=tokenizer.eos_token_id
        )
        

        new_tokens = generated_tokens[
        0,
        encoded_inputs["input_ids"].shape[1]:
        ]

        generated_text = tokenizer.decode(
        new_tokens,
        skip_special_tokens=True
        )

    return generated_text.strip()

def build_root_cause_prompt(
    incident,
    log_context
):
    return f"""
You are a Senior Site Reliability Engineer performing a production incident review.

Analyze the incident details and logs.

Identify the MOST PROBABLE underlying technical cause.

Rules:
- Return exactly ONE sentence.
- Maximum 20 words.
- Identify the SINGLE primary root cause.
- Focus on causes, not symptoms.
- When multiple failures exist, select the earliest failure that triggered the cascade.
- Do not mention metrics, percentages, latency values, CPU values, or memory values.
- Do not explain your reasoning.
- Do not mention service names.
- Do not mention the incident severity.

Common production failure patterns:

- Redis outage -> cache misses -> database overload
- Connection pool exhaustion -> request timeout cascade
- Liveness probe failures -> CrashLoopBackOff
- Upstream dependency failures -> circuit breaker activation
- Database contention -> elevated latency and request failures

Incident Details:
Severity: {incident.severity}
Preliminary Finding: {incident.root_cause}

Logs:
{log_context}

Root Cause:
""".strip()

def build_recommendation_prompt(
    incident,
    log_context,
    root_cause
):
    return f"""
You are a Senior Site Reliability Engineer performing a production incident review.

Provide the SINGLE best remediation for preventing recurrence of the incident.

Rules:
- Return exactly ONE sentence.
- Be specific and technically actionable.
- Focus on the most probable engineering fix.
- Include preventive measures, not just immediate recovery steps.
- Prefer recommendations involving:
  - circuit breakers
  - retries with exponential backoff
  - connection pool tuning
  - caching strategies
  - autoscaling
  - Kubernetes health checks
  - failover mechanisms
  - rate limiting
  - resource allocation
  - monitoring and alerting
- Avoid generic actions such as:
  - restart the service
  - restart the instance
  - investigate logs
  - contact support
unless they are the primary corrective action.
- Do not repeat the root cause.
- Do not repeat the incident description.
- Do not mention service names.
- Do not explain your reasoning.

When possible, recommend:
- failover mechanisms
- autoscaling policies
- connection pool tuning
- circuit breaker tuning
- cache protection
- database protection
- health-check corrections

Do not recommend restarting services unless restart is the primary corrective action.



Root Cause:
{root_cause}

Logs:
{log_context}

Recommendation:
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

    if len(normalized_cause.split()) < 3:
        raise ValueError(
            "Hugging Face returned an incomplete root cause"
        )

    if len(
    normalized_recommendation
    ) < 20:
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



def should_use_huggingface_rca():
    value = os.getenv(
        "USE_HUGGINGFACE_RCA",
        ""
    ).strip().lower()

    print(
        "USE_HUGGINGFACE_RCA VALUE =",
        value
    )

    return value in {
        "1",
        "true",
        "yes",
        "on"
    }