import logging
import os
from functools import lru_cache

import torch
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer
)


logger = logging.getLogger(__name__)

MODEL_NAME = "Qwen/Qwen2.5-1.5B-Instruct"
MAX_INPUT_TOKENS = 512
MAX_OUTPUT_TOKENS = 200



def validate_root_cause_against_evidence(
    root_cause,
    evidence
):
    root = root_cause.lower()

    if (
        "redis" in root and
        "redis_failure" not in evidence
    ):
        raise ValueError(
            "Root cause references Redis without evidence."
        )

    if (
        "network" in root and
        "network_failure" not in evidence
    ):
        raise ValueError(
            "Root cause references network issue without evidence."
        )

    if (
        "kubernetes" in root and
        "crash_loop" not in evidence
    ):
        raise ValueError(
            "Root cause references Kubernetes without evidence."
        )

EVIDENCE_PRIORITY = {
    "memory_exhaustion": 100,
    "connection_pool_exhaustion": 90,
    "redis_failure": 85,
    "failed_health_check": 80,
    "circuit_breaker": 70,
    "request_timeout": 40
}






def get_primary_signal(evidence):
    if not evidence:
        return "unknown"

    return max(
        evidence,
        key=lambda x: EVIDENCE_PRIORITY.get(x, 0)
    )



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

    evidence = extract_evidence(log_context)
    primary_signal = get_primary_signal(evidence)
    return f"""
You are a Senior Site Reliability Engineer performing a production incident review.

Analyze the incident details and logs.

Identify the MOST PROBABLE underlying technical cause.


Primary Evidence:
{primary_signal}

Supporting Evidence:
{", ".join(evidence)}

Evidence Detected:
{", ".join(evidence)}


CRITICAL:

The detected evidence was extracted directly from logs.

Use the detected evidence as the primary source for root-cause determination.

Do not introduce causes outside the detected evidence list.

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

Evidence-Based Analysis Rules:

- Use only failures explicitly present in the logs.
- Do not infer Redis failures unless Redis is named.
- Do not infer cache failures unless cache components are named.
- Do not infer network failures unless connectivity errors are present.
- Do not infer Kubernetes failures unless Kubernetes events are present.
- Do not infer database failures unless database evidence is present.
- If multiple failures exist, identify the first directly observed failure.

CRITICAL RULE:

Evidence Priority Order:
1. Application and system logs
2. Error messages
3. Metrics mentioned in logs
4. Incident description

Always prioritize higher-ranked evidence.

Do not invent preceding failures, hidden causes, or missing events.
If a causal step is not present in the logs, do not include it.

Do not assume:
- Redis failures
- Cache problems
- Connection pool exhaustion
- Memory leaks
- Network failures
- Kubernetes issues

unless explicitly mentioned in the incident details or logs.


Incident Details:

Reported Incident Description:
{incident.root_cause}

WARNING:
This description may be inaccurate.

When incident metadata conflicts with logs,
treat the logs as authoritative.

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

Provide the SINGLE most effective remediation that would prevent recurrence.

Rules:
- Return exactly ONE sentence.
- Be specific and technically actionable.
- Base your recommendation ONLY on evidence present in the root cause and logs.
- Recommend the corrective action most closely related to the identified failure.
- Focus on prevention, not immediate recovery.
- Do not repeat the root cause.
- Do not repeat the incident description.
- Do not mention service names.
- Do not explain your reasoning.

CRITICAL:
- Do not introduce technologies, systems, or failure modes that are not present in the logs.
- Do not recommend connection pool tuning unless a connection pool issue is explicitly mentioned.
- Do not recommend circuit breakers unless upstream failures or circuit breakers are explicitly mentioned.
- Do not recommend retries unless retries are explicitly relevant.
- Do not recommend caching solutions unless cache-related failures are explicitly mentioned.
- Do not recommend Kubernetes actions unless Kubernetes-related failures are explicitly mentioned.

Examples:

Root Cause:
Unhandled application exception during request processing.

Recommendation:
Implement structured exception handling, improve error logging, and add automated tests covering the failing execution path.

Root Cause:
Database connection pool exhaustion caused request timeouts.

Recommendation:
Increase connection pool capacity, identify leaked connections, and monitor pool utilization thresholds.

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

def extract_evidence(log_context):
    text = log_context.lower()

    evidence = []

    if "outofmemoryerror" in text:
        evidence.append("memory_exhaustion")

    if "jvm heap" in text:
        evidence.append("memory_exhaustion")

    if "oomkilled" in text:
        evidence.append("memory_exhaustion")

    if "connection pool" in text:
        evidence.append("connection_pool_exhaustion")

    if "redis" in text:
        evidence.append("redis_failure")

    if "cache miss" in text:
        evidence.append("cache_failure")

    if "crashloopbackoff" in text:
        evidence.append("crash_loop")

    if "liveness probe" in text:
        evidence.append("failed_health_check")

    if "circuit breaker" in text:
        evidence.append("circuit_breaker")

    if "timeout" in text:
        evidence.append("request_timeout")

    if "nullpointerexception" in text:
        evidence.append("application_exception")

    if "unhandled exception" in text:
        evidence.append("application_exception")

    if "process terminated" in text:
        evidence.append("process_termination")
    
    if "out of memory" in text:
        evidence.append("memory_exhaustion")
    
    if "heap exhausted" in text:
        evidence.append("memory_exhaustion")
    
    if "heap usage" in text:
        evidence.append("memory_exhaustion")
    
    if "sql query timeout" in text:
        evidence.append("database_timeout")
    
    if "database timeout" in text:
        evidence.append("database_timeout")
    
    if "process terminated" in text:
        evidence.append("process_termination")
    
    if "active connections exceeded" in text:
        evidence.append("connection_pool_exhaustion")

    return sorted(set(evidence))

def validate_generated_result(
    root_cause,
    recommendation,
    log_context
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
    CLAIM_TO_EVIDENCE = {
    "redis": "redis_failure",
    "cache": "cache_failure",
    "network": "network_failure",
    "kubernetes": "crash_loop",
    "liveness probe": "failed_health_check",
    "connection pool": "connection_pool_exhaustion"
}
    evidence = extract_evidence(log_context)

    for claim, required_evidence in CLAIM_TO_EVIDENCE.items():
        if (claim in normalized_cause
        and required_evidence not in evidence
        ):
            raise ValueError(
                f"Generated unsupported claim: {claim}")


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

def generate_huggingface_rca(
    incident,
    log_context
):
    """
    Generate an RCA using two separate model calls.

    1. Generate root cause
    2. Validate against extracted evidence
    3. Retry once if hallucinations are detected
    4. Generate recommendation
    """

    if not should_use_huggingface_rca():
        raise RuntimeError(
            "Hugging Face RCA is disabled; falling back to the rule-based analyzer."
        )

    evidence = extract_evidence(
        log_context
    )

    primary_signal = get_primary_signal(
        evidence
    )

    #
    # FIRST ATTEMPT
    #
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

    try:

        validate_root_cause_against_evidence(
            root_cause,
            evidence
        )

    except ValueError as e:

        print("\n" + "=" * 70)
        print("RETRYING WITH EVIDENCE CONSTRAINTS")
        print("=" * 70)
        print("Validation Error:", str(e))
        print("Primary Evidence:", primary_signal)
        print("Supporting Evidence:", evidence)

        retry_prompt = f"""
You previously generated a root cause containing unsupported claims.

Primary Evidence:
{primary_signal}

Supporting Evidence:
{", ".join(evidence)}

Logs:
{log_context}

Rules:
- Return exactly ONE sentence.
- Use ONLY the evidence provided.
- Select the primary technical failure.
- Do not introduce Redis unless redis_failure exists.
- Do not introduce network failures unless network_failure exists.
- Do not introduce Kubernetes failures unless crash_loop exists.
- Do not invent hidden causes.
- Do not invent preceding causes.
- Do not mention technologies not supported by evidence.

Root Cause:
""".strip()

        root_cause = generate_text(
            retry_prompt
        )

        root_cause = clean_generated_text(
            root_cause
        )

        validate_root_cause_against_evidence(
            root_cause,
            evidence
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
        recommendation,
        log_context
    )

    return {
        "root_cause": root_cause,
        "recommendation": recommendation,
        "confidence_score": 0.75,
        "model_name": MODEL_NAME
    }