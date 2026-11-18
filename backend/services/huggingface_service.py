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

def get_canonical_rca(evidence):

    evidence_set = set(evidence)

    if {
        "memory_exhaustion",
        "process_termination"
    }.issubset(evidence_set):

        return {
            "category": "MEMORY",

            "root_cause":
            "JVM heap exhaustion caused process termination.",

            "recommendation":
            (
                "Increase JVM heap allocation, implement "
                "heap utilization monitoring, and investigate "
                "memory leaks."
            ),

            "confidence_score":
            0.90
        }

    if {
        "connection_pool_exhaustion",
        "request_timeout"
    }.issubset(evidence_set):

        return {
            "category": "DATABASE",

            "root_cause":
            "Database connection pool exhaustion caused request failures.",

            "recommendation":
            (
                "Increase connection pool capacity and "
                "monitor pool utilization thresholds."
            ),

            "confidence_score":
            0.90
        }

    if {
        "redis_failure",
        "cache_failure"
    }.issubset(evidence_set):

        return {
            "category": "CACHE",

            "root_cause":
            (
                "Redis unavailability caused cache failures "
                "and downstream service degradation."
            ),

            "recommendation":
            (
                "Implement Redis high availability and "
                "automated failover protection."
            ),

            "confidence_score":
            0.92
        }

    if {
        "application_exception"
    }.issubset(evidence_set):

        return {
            "category": "APPLICATION",

            "root_cause":
            (
                "Unhandled application exception disrupted "
                "request processing."
            ),

            "recommendation":
            (
                "Implement structured exception handling, "
                "improve error logging, and add automated "
                "test coverage."
            ),

            "confidence_score":
            0.60
        }

    if (
        {
            "crash_loop",
            "failed_health_check"
        }.issubset(evidence_set)
    ):

        return {
            "category": "KUBERNETES",

            "root_cause":
            (
                "Repeated liveness probe failures caused "
                "pod restarts and CrashLoopBackOff."
            ),

            "recommendation":
            (
                "Investigate application startup behavior, "
                "review probe configuration, and monitor "
                "container health metrics."
            ),

            "confidence_score":
            0.88
        }

    return None




def build_root_cause_prompt(
    incident,
    log_context
):
    evidence = extract_evidence(
        log_context
    )

    primary_signal = get_primary_signal(
        evidence
    )

    return f"""
You are a Senior Site Reliability Engineer.

Determine the SINGLE primary technical root cause.

Primary Evidence:
{primary_signal}

Supporting Evidence:
{", ".join(evidence)}

Logs:
{log_context}

Rules:
- Return exactly ONE sentence.
- Maximum 20 words.
- Use only the provided evidence.
- Select the earliest direct failure.
- Do not explain reasoning.
- Do not mention incident severity.
- Do not mention service names.
- Do not introduce systems not present in evidence.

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

Do not recommend:
- restarting services
- restarting processes
- restarting containers

unless restart is the only corrective action available.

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
JVM heap exhaustion caused process termination.

Recommendation:
Increase JVM heap allocation, implement heap utilization monitoring, and investigate memory leaks to prevent future memory exhaustion.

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

def calculate_confidence_score(
    evidence,
    root_cause
):
    score = 0.50

    # Strong evidence signals
    evidence_weights = {
        "memory_exhaustion": 0.20,
        "connection_pool_exhaustion": 0.20,
        "redis_failure": 0.20,
        "cache_failure": 0.15,
        "crash_loop": 0.20,
        "failed_health_check": 0.15,
        "circuit_breaker": 0.15,
        "database_timeout": 0.10,
        "request_timeout": 0.05,
        "application_exception": 0.05,
        "process_termination": 0.05
    }

    for signal in evidence:
        score += evidence_weights.get(signal, 0)

    # Root-cause alignment bonus
    root = root_cause.lower()

    if (
        "memory" in root
        and "memory_exhaustion" in evidence
    ):
        score += 0.05

    if (
        "connection pool" in root
        and "connection_pool_exhaustion" in evidence
    ):
        score += 0.05

    if (
        "redis" in root
        and "redis_failure" in evidence
    ):
        score += 0.05

    if (
        "circuit breaker" in root
        and "circuit_breaker" in evidence
    ):
        score += 0.05

    return round(
        min(score, 0.95),
        2
    )

def validate_recommendation_against_evidence(
    recommendation,
    evidence
):
    recommendation = recommendation.lower()

    recommendation_to_evidence = {
        "redis": "redis_failure",
        "cache": "cache_failure",
        "connection pool": "connection_pool_exhaustion",
        "circuit breaker": "circuit_breaker",
        "liveness probe": "failed_health_check",
        "kubernetes": "crash_loop",
        "jvm": "memory_exhaustion",
        "heap": "memory_exhaustion",
        "memory leak": "memory_exhaustion"
    }

    for term, required_evidence in (
        recommendation_to_evidence.items()
    ):
        if (
            term in recommendation
            and required_evidence not in evidence
        ):
            raise ValueError(
                f"Recommendation references "
                f"'{term}' without supporting evidence."
            )

def validate_primary_signal_alignment(
    root_cause,
    evidence
):
    primary = get_primary_signal(
        evidence
    )

    root = root_cause.lower()

    signal_keywords = {
        "memory_exhaustion": [
            "memory",
            "heap",
            "outofmemory"
        ],

        "connection_pool_exhaustion": [
            "connection pool"
        ],

        "redis_failure": [
            "redis"
        ],

        "application_exception": [
            "exception"
        ],

        "crash_loop": [
            "crashloop",
            "liveness"
        ]
    }

    keywords = signal_keywords.get(
        primary,
        []
    )

    if keywords and not any(
        keyword in root
        for keyword in keywords
    ):
        raise ValueError(
            f"Root cause does not align with primary evidence: {primary}"
        )

def classify_root_cause(evidence):
    evidence_set = set(evidence)

    if "memory_exhaustion" in evidence_set:
        return "MEMORY"

    if "connection_pool_exhaustion" in evidence_set:
        return "DATABASE"

    if "redis_failure" in evidence_set:
        return "CACHE"

    if (
        "crash_loop" in evidence_set
        or "failed_health_check" in evidence_set
    ):
        return "KUBERNETES"

    if "circuit_breaker" in evidence_set:
        return "DEPENDENCY"

    if "application_exception" in evidence_set:
        return "APPLICATION"

    return "UNKNOWN"

def apply_confidence_penalties(
    score,
    root_cause,
    evidence,
    retry_used
):
    root = root_cause.lower()

    if retry_used:
        score -= 0.10

    if len(root.split()) > 20:
        score -= 0.05

    if (
        "redis connection pool" in root
        and "connection_pool_exhaustion"
        not in evidence
    ):
        score -= 0.15

    return max(
        0.50,
        round(score, 2)
    )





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
            "Empty root cause"
        )

    if not normalized_recommendation:
        raise ValueError(
            "Empty recommendation"
        )

    if len(normalized_cause.split()) < 3:
        raise ValueError(
            "Root cause too short"
        )

    if len(normalized_recommendation.split()) < 5:
        raise ValueError(
            "Recommendation too short"
        )

    for phrase in invalid_phrases:

        if phrase in normalized_cause:
            raise ValueError(
                f"Invalid root cause: {phrase}"
            )

        if phrase in normalized_recommendation:
            raise ValueError(
                f"Invalid recommendation: {phrase}"
            )

    evidence = extract_evidence(
        log_context
    )

    claim_to_evidence = {
        "redis": "redis_failure",
        "cache": "cache_failure",
        "network": "network_failure",
        "kubernetes": "crash_loop",
        "connection pool": "connection_pool_exhaustion",
        "liveness probe": "failed_health_check"
    }

    for claim, required_evidence in (
        claim_to_evidence.items()
    ):

        if (
            claim in normalized_cause
            and required_evidence not in evidence
        ):
            raise ValueError(
                f"Unsupported root-cause claim: {claim}"
            )

        if (
            claim in normalized_recommendation
            and required_evidence not in evidence
        ):
            raise ValueError(
                f"Unsupported recommendation claim: {claim}"
            )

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

def validate_primary_signal_alignment(
    root_cause,
    evidence
):
    primary = get_primary_signal(
        evidence
    )

    root = root_cause.lower()

    signal_keywords = {
        "memory_exhaustion": [
            "memory",
            "heap",
            "outofmemory"
        ],

        "connection_pool_exhaustion": [
            "connection pool"
        ],

        "redis_failure": [
            "redis"
        ],

        "application_exception": [
            "exception"
        ],

        "crash_loop": [
            "crashloop",
            "liveness"
        ]
    }

    keywords = signal_keywords.get(
        primary,
        []
    )

    if keywords and not any(
        keyword in root
        for keyword in keywords
    ):
        raise ValueError(
            f"Root cause does not align with primary evidence: {primary}"
        )


def classify_root_cause(
    evidence
):
    evidence_set = set(evidence)

    if "memory_exhaustion" in evidence_set:
        return "MEMORY"

    if "connection_pool_exhaustion" in evidence_set:
        return "DATABASE"

    if "redis_failure" in evidence_set:
        return "CACHE"

    if (
        "crash_loop" in evidence_set
        or "failed_health_check" in evidence_set
    ):
        return "KUBERNETES"

    if "circuit_breaker" in evidence_set:
        return "DEPENDENCY"

    if "application_exception" in evidence_set:
        return "APPLICATION"

    return "UNKNOWN"


def generate_huggingface_rca(
    incident,
    log_context
):
    if not should_use_huggingface_rca():
        raise RuntimeError(
            "Hugging Face RCA disabled."
        )

    evidence = extract_evidence(
        log_context
    )
    canonical_result = get_canonical_rca(
    evidence
    )
    
    if canonical_result:
        print(
        "CANONICAL RCA SELECTED"
        )
        
        return {
        **canonical_result,
        "model_name":
        "canonical-rule-engine"
        }

    primary_signal = get_primary_signal(
        evidence
    )

    retry_used = False

    #
    # ROOT CAUSE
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

        validate_primary_signal_alignment(
            root_cause,
            evidence
        )

    except ValueError as exc:

        retry_used = True

        print("\n" + "=" * 70)
        print(
            "RETRYING ROOT CAUSE WITH PRIMARY SIGNAL ENFORCEMENT"
        )
        print("=" * 70)
        print(str(exc))

        retry_prompt = f"""
Determine the SINGLE primary root cause.

Primary Evidence:
{primary_signal}

Supporting Evidence:
{", ".join(evidence)}

Logs:
{log_context}

CRITICAL:
The root cause MUST directly reference the primary evidence.

Return exactly ONE sentence.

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

        validate_primary_signal_alignment(
            root_cause,
            evidence
        )

    #
    # RECOMMENDATION
    #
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

    try:

        validate_recommendation_against_evidence(
            recommendation,
            evidence
        )

    except ValueError as exc:

        retry_used = True

        print("\n" + "=" * 70)
        print(
            "RETRYING RECOMMENDATION"
        )
        print("=" * 70)
        print(str(exc))

        recommendation_retry_prompt = f"""
Root Cause:
{root_cause}

Primary Evidence:
{primary_signal}

Supporting Evidence:
{", ".join(evidence)}

Logs:
{log_context}

Generate exactly ONE preventive recommendation.

The recommendation must directly address the primary evidence.

Do not recommend:
- restarting services
- increasing unrelated resources
- unsupported technologies

Recommendation:
""".strip()

        recommendation = generate_text(
            recommendation_retry_prompt
        )

        recommendation = clean_generated_text(
            recommendation
        )

        validate_recommendation_against_evidence(
            recommendation,
            evidence
        )

    #
    # FINAL VALIDATION
    #
    validate_generated_result(
        root_cause,
        recommendation,
        log_context
    )

    #
    # CONFIDENCE
    #
    confidence_score = (
        calculate_confidence_score(
            evidence,
            root_cause
        )
    )

    confidence_score = (
        apply_confidence_penalties(
            confidence_score,
            root_cause,
            evidence,
            retry_used
        )
    )


    category = classify_root_cause(
    evidence
    )



    #
    # DEBUG
    #
    print("\n" + "=" * 70)
    print("PRIMARY SIGNAL")
    print("=" * 70)
    print(primary_signal)

    print("\nHUGGING FACE ROOT CAUSE")
    print("=" * 70)
    print(root_cause)

    print("\nHUGGING FACE RECOMMENDATION")
    print("=" * 70)
    print(recommendation)

    print("\nCONFIDENCE SCORE")
    print("=" * 70)
    print(
        f"{confidence_score:.2f}"
    )

    print("=" * 70 + "\n")

    return {
    "category": category,
    "root_cause": root_cause,
    "recommendation": recommendation,
    "confidence_score": confidence_score,
    "model_name": MODEL_NAME
    }