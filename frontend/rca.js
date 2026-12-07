window.API_URL = window.API_URL || "http://127.0.0.1:8000";

const $ = (id) => document.getElementById(id);

/* =====================================================
   1. COMMON HELPERS
===================================================== */

function escapeHtml(value) {
  return String(value ?? "-").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  })[char]);
}

function getData(payload) {
  return payload?.data ?? payload ?? {};
}

function getArray(payload, keys = []) {
  if (Array.isArray(payload)) return payload;

  const data = getData(payload);

  if (Array.isArray(data)) return data;

  for (const key of keys) {
    if (Array.isArray(data?.[key])) return data[key];
    if (Array.isArray(payload?.[key])) return payload[key];
  }

  return [];
}

function formatConfidence(value) {
  if (value === null || value === undefined || value === "") {
    return null;
  }

  const number = Number(value);

  if (!Number.isFinite(number)) return null;

  return Math.max(
    0,
    Math.min(100, Math.round(number <= 1 ? number * 100 : number))
  );
}

function formatDate(value) {
  if (!value) return "Date unavailable";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return String(value);

  return date.toLocaleString();
}

function cleanRootCause(value, service) {
  let result = String(value || "Not available");

  result = result.replace(
    /No related logs were available to verify this finding\.?/gi,
    ""
  );

  result = result.replace(
    /^Incident-only assessment for [^:]+:\s*/i,
    ""
  );

  return result.trim();
}

function getSeverityClass(value) {
  const severity = String(value || "").toLowerCase();

  if (severity.includes("critical")) return "critical";
  if (severity.includes("high") || severity.includes("error")) return "high";
  if (severity.includes("medium") || severity.includes("warning")) return "warning";

  return "info";
}

/* =====================================================
   2. INCIDENT CLASSIFICATION
   Use incident text first, not the service name.
===================================================== */

function classifyIncident(rootCause, incidentMessage) {

  const text = `${incidentMessage || ""} ${rootCause || ""}`
    .toLowerCase();

  if (
    /operating system|os is not responding|system not responding|server not responding|kernel panic|system hang|system unresponsive/.test(text)
  ) {
    return "operating-system";
  }

  if (
    /database|sql|query timeout|connection pool|deadlock|mysql|postgres|database connection/.test(text)
  ) {
    return "database";
  }

  if (
    /out of memory|memory leak|memory usage|high memory|heap|oom|ram/.test(text)
  ) {
    return "memory";
  }

  if (
    /cpu|processor|high load|cpu saturation|high utilization/.test(text)
  ) {
    return "cpu";
  }

  if (
    /connection failed|connection refused|connectivity|network failure|connection reset|unable to connect/.test(text)
  ) {
    return "connectivity";
  }

  if (
    /502|503|504|gateway|upstream|api timeout|bad gateway|server unavailable/.test(text)
  ) {
    return "gateway";
  }

  if (
    /payment|transaction|billing|refund|payment gateway/.test(text)
  ) {
    return "payment";
  }

  if (
    /latency|slow response|slow request|response time|performance|timeout/.test(text)
  ) {
    return "performance";
  }

  return "general";
}

/* =====================================================
   3. PROFESSIONAL RCA CONTENT GENERATOR
===================================================== */

function generateRCAContent(rootCause, incidentMessage, service) {

  const category = classifyIncident(rootCause, incidentMessage);

  const serviceName = service || "the affected service";

  const content = {
    category: "Application-Level Incident",
    assessment: `The available incident description indicates an application-level issue affecting ${serviceName}. Further investigation of application logs and service metrics is required to establish the precise failure mechanism.`,
    impact: `The affected service may experience degraded functionality or interrupted requests until the underlying issue is resolved.`,
    resolution: [],
    validation: [],
    prevention: []
  };

  switch (category) {

    /* OPERATING SYSTEM */

    case "operating-system":

      content.category = "Operating System / Infrastructure Issue";

      content.assessment =
        `The incident indicates that the operating system or host environment may not be responding correctly. This can prevent ${serviceName} from processing requests and communicating with its dependencies. System-level diagnostics are needed to identify whether the cause is resource exhaustion, a stalled process, kernel-level failure or host instability.`;

      content.impact =
        "Application availability, background processing and dependent service communication may be affected.";

      content.resolution = [
        {
          title: "Check host availability",
          detail: `Verify whether the host running ${serviceName} is reachable and responding to basic system health checks.`
        },
        {
          title: "Inspect system resource utilization",
          detail: "Review CPU, memory, disk space, disk I/O and system load to identify possible resource exhaustion."
        },
        {
          title: "Examine operating system logs",
          detail: "Inspect system and kernel logs around the incident timestamp for crashes, stalled processes and hardware-related errors."
        },
        {
          title: "Verify application processes",
          detail: `Check whether ${serviceName} and its required background processes are running normally.`
        },
        {
          title: "Investigate infrastructure changes",
          detail: "Review recent patches, configuration updates and infrastructure changes that may have affected system stability."
        }
      ];

      content.validation = [
        {
          title: "Confirm system responsiveness",
          detail: "Verify that the host responds to health checks and administrative commands."
        },
        {
          title: "Verify application availability",
          detail: "Confirm that the affected application and its dependencies are operational."
        },
        {
          title: "Monitor resource stability",
          detail: "Ensure CPU, memory and disk utilization remain within expected operating ranges."
        }
      ];

      content.prevention = [
        {
          title: "Implement infrastructure monitoring",
          detail: "Monitor host availability, resource utilization and system health continuously."
        },
        {
          title: "Configure system-level alerts",
          detail: "Generate alerts for host unavailability, resource exhaustion and unexpected process termination."
        },
        {
          title: "Maintain operational readiness",
          detail: "Establish regular patch management, infrastructure health reviews and recovery procedures."
        }
      ];

      break;

    /* DATABASE */

    case "database":

      content.category = "Database Connectivity / Query Issue";

      content.assessment =
        `The incident indicates a possible database connectivity or query-execution problem affecting ${serviceName}. Connection-pool exhaustion, slow queries, database locks or insufficient database resources may prevent application operations from completing successfully.`;

      content.impact =
        "Database-dependent requests may become slow or fail, potentially affecting transactions and other application operations.";

      content.resolution = [
        {
          title: "Verify database availability",
          detail: `Confirm that ${serviceName} can reach the configured database endpoint and establish connections successfully.`
        },
        {
          title: "Inspect slow queries",
          detail: "Review query execution plans, database locks, deadlocks and long-running transactions."
        },
        {
          title: "Review connection-pool utilization",
          detail: "Check active connections, pool limits, connection wait time and possible connection leaks."
        },
        {
          title: "Inspect database resources",
          detail: "Evaluate database CPU, memory, storage and active connection utilization."
        },
        {
          title: "Review recent changes",
          detail: "Investigate database configuration changes and application deployments introduced before the incident."
        }
      ];

      content.validation = [
        {
          title: "Verify database connectivity",
          detail: "Confirm that the application can establish database connections without repeated failures."
        },
        {
          title: "Test affected operations",
          detail: "Execute the affected API or transaction and verify successful completion."
        },
        {
          title: "Check query performance",
          detail: "Confirm that query execution time and connection wait time return to expected levels."
        }
      ];

      content.prevention = [
        {
          title: "Monitor database health",
          detail: "Configure alerts for slow queries, connection-pool saturation and database resource pressure."
        },
        {
          title: "Optimize database operations",
          detail: "Review frequently executed queries, indexes and transaction handling."
        },
        {
          title: "Strengthen connection management",
          detail: "Use appropriate connection limits, timeouts and reliable connection cleanup."
        }
      ];

      break;

    /* MEMORY */

    case "memory":

      content.category = "Memory Utilization Issue";

      content.assessment =
        `The incident suggests elevated memory utilization within ${serviceName}. Excessive object allocation, memory leaks, large workloads or insufficient available memory may affect application stability and request processing.`;

      content.impact =
        "Sustained memory pressure may cause slow responses, garbage-collection overhead, process termination or application instability.";

      content.resolution = [
        {
          title: "Identify memory-consuming processes",
          detail: `Inspect processes and application components associated with ${serviceName} to identify unusually high memory consumption.`
        },
        {
          title: "Analyze application memory usage",
          detail: "Review heap utilization, garbage collection and memory allocation patterns."
        },
        {
          title: "Investigate potential memory leaks",
          detail: "Look for continuously growing objects, unclosed resources and retained references."
        },
        {
          title: "Review workload and configuration",
          detail: "Check request volume, payload sizes, worker counts and memory limits."
        },
        {
          title: "Inspect recent changes",
          detail: "Compare memory behavior before and after recent application releases."
        }
      ];

      content.validation = [
        {
          title: "Monitor memory utilization",
          detail: "Confirm that memory usage decreases and remains stable after corrective action."
        },
        {
          title: "Check application stability",
          detail: "Verify that unexpected restarts and out-of-memory events no longer occur."
        },
        {
          title: "Observe application performance",
          detail: "Check response times and error rates during normal workload."
        }
      ];

      content.prevention = [
        {
          title: "Configure memory alerts",
          detail: "Set monitoring thresholds for sustained memory pressure and unexpected memory growth."
        },
        {
          title: "Perform memory profiling",
          detail: "Use profiling and heap analysis to identify potential memory leaks."
        },
        {
          title: "Conduct load testing",
          detail: "Test memory behavior under expected and peak workloads."
        }
      ];

      break;

    /* CPU */

    case "cpu":

      content.category = "CPU Utilization / Processing Issue";

      content.assessment =
        `The incident suggests elevated CPU utilization or processing pressure affecting ${serviceName}. Resource-intensive operations, excessive traffic or inefficient application processing may be contributing to the issue.`;

      content.impact =
        "CPU saturation can increase request latency, reduce throughput and affect the responsiveness of dependent services.";

      content.resolution = [
        {
          title: "Identify CPU-intensive processes",
          detail: `Inspect the processes and workloads consuming CPU resources on the host running ${serviceName}.`
        },
        {
          title: "Analyze application execution",
          detail: "Review expensive operations, processing loops, thread utilization and background jobs."
        },
        {
          title: "Check incoming workload",
          detail: "Evaluate request volume and identify unexpected traffic spikes or resource-intensive requests."
        },
        {
          title: "Inspect system metrics",
          detail: "Review CPU utilization, load averages and available compute resources."
        }
      ];

      content.validation = [
        {
          title: "Confirm CPU recovery",
          detail: "Verify that CPU utilization returns to the expected operating range."
        },
        {
          title: "Test application responsiveness",
          detail: "Confirm that request latency and throughput improve."
        },
        {
          title: "Monitor workload behavior",
          detail: "Ensure that background jobs and application workers remain stable."
        }
      ];

      content.prevention = [
        {
          title: "Implement CPU monitoring",
          detail: "Configure alerts for sustained CPU saturation and unusual load patterns."
        },
        {
          title: "Optimize application processing",
          detail: "Profile resource-intensive operations and improve inefficient processing paths."
        },
        {
          title: "Plan system capacity",
          detail: "Conduct load testing and review compute capacity for expected peak demand."
        }
      ];

      break;

    /* CONNECTIVITY */

    case "connectivity":

      content.category = "Service Connectivity Issue";

      content.assessment =
        `The incident suggests that ${serviceName} may be experiencing communication failures with a required endpoint or dependency. Network connectivity, endpoint configuration, DNS resolution or unavailable dependent services may be contributing factors.`;

      content.impact =
        "Requests that depend on the affected connection may fail, time out or experience degraded performance.";

      content.resolution = [
        {
          title: "Verify service availability",
          detail: `Confirm that ${serviceName} and the required dependent services are running and accepting connections.`
        },
        {
          title: "Check network communication",
          detail: "Verify DNS resolution, hostnames, ports and connectivity between the affected components."
        },
        {
          title: "Inspect endpoint configuration",
          detail: "Review service URLs, network settings, firewall rules and connection parameters."
        },
        {
          title: "Analyze connection errors",
          detail: "Inspect application logs for connection refused, connection reset and timeout messages."
        }
      ];

      content.validation = [
        {
          title: "Verify endpoint communication",
          detail: "Confirm successful communication between the affected service and its dependencies."
        },
        {
          title: "Test application operations",
          detail: "Execute the affected requests and verify that they complete successfully."
        },
        {
          title: "Review error trends",
          detail: "Confirm that connection-related errors no longer appear in recent logs."
        }
      ];

      content.prevention = [
        {
          title: "Monitor dependency availability",
          detail: "Implement health checks for critical service endpoints."
        },
        {
          title: "Configure connectivity alerts",
          detail: "Alert developers when connection failures or network latency exceed expected thresholds."
        },
        {
          title: "Improve failure handling",
          detail: "Use bounded retries, appropriate timeouts and controlled recovery behavior."
        }
      ];

      break;

    /* PAYMENT */

    case "payment":

      content.category = "Payment Processing Issue";

      content.assessment =
        `The incident indicates a possible problem in the payment or transaction-processing workflow of ${serviceName}. Payment-provider availability, request failures, authentication issues or transaction handling may be contributing factors.`;

      content.impact =
        "Payment operations may fail or remain incomplete, potentially affecting transaction processing and customer-facing workflows.";

      content.resolution = [
        {
          title: "Inspect failed transactions",
          detail: "Review transaction records, payment response codes and failed request details."
        },
        {
          title: "Verify payment-provider availability",
          detail: "Check the payment provider's API health, response times and reported service errors."
        },
        {
          title: "Validate payment configuration",
          detail: "Review API credentials, authentication settings and gateway endpoint configuration."
        },
        {
          title: "Check transaction consistency",
          detail: "Verify transaction status before retrying failed operations to prevent duplicate processing."
        },
        {
          title: "Review application changes",
          detail: "Investigate recent payment-service deployments and configuration changes."
        }
      ];

      content.validation = [
        {
          title: "Execute a controlled transaction",
          detail: "Perform a test transaction and verify that the expected response is received."
        },
        {
          title: "Verify transaction records",
          detail: "Confirm that transaction status and stored records are consistent."
        },
        {
          title: "Review payment error rates",
          detail: "Check provider response times and payment failure trends."
        }
      ];

      content.prevention = [
        {
          title: "Monitor payment reliability",
          detail: "Configure alerts for payment failures, provider latency and transaction errors."
        },
        {
          title: "Protect transaction integrity",
          detail: "Use idempotency controls and safe retry policies to prevent duplicate transactions."
        },
        {
          title: "Monitor external dependencies",
          detail: "Track payment-provider availability and API response behavior."
        }
      ];

      break;

    /* API GATEWAY */

    case "gateway":

      content.category = "API Gateway / Upstream Service Issue";

      content.assessment =
        `The incident indicates a possible gateway or upstream communication problem affecting ${serviceName}. Unavailable dependencies, upstream timeouts, endpoint errors or network communication issues may be contributing factors.`;

      content.impact =
        "API requests may fail or experience increased latency, affecting clients and dependent application workflows.";

      content.resolution = [
        {
          title: "Inspect gateway error responses",
          detail: "Review gateway logs and identify the affected endpoints and HTTP response codes."
        },
        {
          title: "Check upstream service health",
          detail: "Verify that upstream services are running and responding to requests."
        },
        {
          title: "Review gateway configuration",
          detail: "Inspect routing rules, upstream endpoints and timeout settings."
        },
        {
          title: "Investigate dependency communication",
          detail: "Check DNS resolution, network connectivity and upstream response times."
        }
      ];

      content.validation = [
        {
          title: "Test affected API endpoints",
          detail: "Confirm that the gateway returns the expected successful responses."
        },
        {
          title: "Verify upstream availability",
          detail: "Confirm that dependent services respond within configured time limits."
        },
        {
          title: "Review gateway metrics",
          detail: "Check error rates, request latency and failed upstream calls."
        }
      ];

      content.prevention = [
        {
          title: "Monitor upstream health",
          detail: "Implement health checks and availability monitoring for dependent services."
        },
        {
          title: "Configure API alerts",
          detail: "Alert on increased 5xx errors, request latency and upstream failures."
        },
        {
          title: "Strengthen gateway resilience",
          detail: "Review timeout handling, bounded retries and controlled failure responses."
        }
      ];

      break;

    /* PERFORMANCE */

    case "performance":

      content.category = "Application Performance Issue";

      content.assessment =
        `The incident indicates a possible application performance degradation affecting ${serviceName}. Slow application operations, dependency latency, inefficient queries or resource pressure may be contributing factors.`;

      content.impact =
        "Users and dependent services may experience slow responses, increased timeouts and reduced application throughput.";

      content.resolution = [
        {
          title: "Identify slow application operations",
          detail: "Review request traces and application logs to identify operations with unusually high execution time."
        },
        {
          title: "Inspect dependent services",
          detail: "Evaluate database queries, external APIs and background tasks involved in the affected workflow."
        },
        {
          title: "Review system resources",
          detail: "Check CPU, memory, disk I/O and network utilization."
        },
        {
          title: "Compare recent changes",
          detail: "Investigate recent releases, configuration changes and workload increases."
        }
      ];

      content.validation = [
        {
          title: "Measure request latency",
          detail: "Confirm that response times return to the expected range."
        },
        {
          title: "Test affected workflows",
          detail: "Verify that the affected operations complete successfully."
        },
        {
          title: "Monitor error rates",
          detail: "Confirm that timeout and performance-related errors decrease."
        }
      ];

      content.prevention = [
        {
          title: "Establish performance monitoring",
          detail: "Track latency, throughput and application error rates."
        },
        {
          title: "Optimize application bottlenecks",
          detail: "Review slow queries, expensive operations and external dependency calls."
        },
        {
          title: "Perform regular load testing",
          detail: "Validate application behavior under expected and peak workloads."
        }
      ];

      break;

    /* GENERAL */

    default:

      content.category = "General Application Incident";

      content.assessment =
        `The available incident details indicate an issue affecting ${serviceName}. The precise failure mechanism cannot yet be established from the description alone. Application logs, timestamps, service metrics and dependency information should be correlated to identify the underlying cause.`;

      content.impact =
        "The affected application workflow may be degraded or unavailable until the failure is investigated and resolved.";

      content.resolution = [
        {
          title: "Identify the first failure event",
          detail: "Inspect application logs around the incident timestamp and locate the earliest related error."
        },
        {
          title: "Investigate the affected component",
          detail: `Review the health, configuration and recent behavior of ${serviceName}.`
        },
        {
          title: "Review dependent services",
          detail: "Check database, API, network and other dependencies involved in the affected workflow."
        },
        {
          title: "Correlate system metrics",
          detail: "Compare CPU, memory, latency and error-rate changes with the incident timeline."
        },
        {
          title: "Review recent changes",
          detail: "Investigate deployments, configuration updates and infrastructure changes before the incident."
        }
      ];

      content.validation = [
        {
          title: "Re-test the affected workflow",
          detail: "Confirm that the original failure no longer occurs."
        },
        {
          title: "Verify service health",
          detail: "Check application availability, response times and error rates."
        },
        {
          title: "Review recent logs",
          detail: "Confirm that the same error pattern is no longer being generated."
        }
      ];

      content.prevention = [
        {
          title: "Improve monitoring coverage",
          detail: "Track application health, service dependencies and abnormal error patterns."
        },
        {
          title: "Configure proactive alerts",
          detail: "Notify developers when similar failures or unusual metric changes occur."
        },
        {
          title: "Document corrective actions",
          detail: "Record the identified cause, resolution and preventive measures for future incidents."
        }
      ];
  }

  return content;
}

/* =====================================================
   3b. BACKEND RECOMMENDATION PARSER
   The backend builds a service- and evidence-specific plan
   ("Root Cause Summary: ... Resolution Steps: 1. ... Validation: - ...
   Prevention: - ..."). Prefer it over the generic templates above.
===================================================== */

const BACKEND_SECTIONS = {
  summary: /^(?:root cause summary|root cause|summary)$/i,
  resolution: /^(?:resolution steps|remediation steps|remediation plan|action items)$/i,
  validation: /^(?:validation|verification)$/i,
  prevention: /^(?:prevention|preventive measures)$/i
};

function splitBackendItems(body) {
  const text = body.replace(/\s+/g, " ").trim();
  if (!text) return [];

  let items = text
    .split(/(?:^|\s+)(?:\d{1,2}[.)]|[-•*])\s+/)
    .map((s) => s.trim())
    .filter(Boolean);

  if (items.length <= 1) {
    items = text
      .split(/(?<=[.!?])\s+(?=[A-Z])/)
      .map((s) => s.trim())
      .filter(Boolean);
  }

  // "Confirm pool exhaustion: compare active vs. maximum..." -> title + detail.
  return items.map((item) => {
    const match = item.match(/^([^:]{3,60}):\s+(.+)$/);
    if (match) {
      const detail = match[2];
      return {
        title: match[1],
        detail: detail.charAt(0).toUpperCase() + detail.slice(1)
      };
    }
    return { title: "", detail: item };
  });
}

function parseBackendRecommendation(rawText) {
  const text = String(rawText || "").trim();
  if (!text) return null;

  const headingRe =
    /(?:^|\s)(Root Cause Summary|Root Cause|Resolution Steps|Remediation Steps|Remediation Plan|Action Items|Validation|Verification|Prevention|Preventive Measures)\s*:/gi;

  const bodies = {};
  let current = null;
  let lastIndex = 0;
  let match;

  while ((match = headingRe.exec(text)) !== null) {
    if (current) bodies[current] = text.slice(lastIndex, match.index);
    current = Object.keys(BACKEND_SECTIONS)
      .find((key) => BACKEND_SECTIONS[key].test(match[1].trim())) || null;
    lastIndex = headingRe.lastIndex;
  }
  if (current) bodies[current] = text.slice(lastIndex);

  const resolution = splitBackendItems(bodies.resolution || "");
  if (!resolution.length) return null;

  const summary = String(bodies.summary || "").replace(/\s+/g, " ").trim();
  const impactMatch = summary.match(/Business impact:\s*(.+)$/i);

  return {
    summary,
    impact: impactMatch ? impactMatch[1].trim() : "",
    resolution,
    validation: splitBackendItems(bodies.validation || ""),
    prevention: splitBackendItems(bodies.prevention || "")
  };
}

/* =====================================================
   4. PROFESSIONAL RECOMMENDATION SECTION
===================================================== */

function renderRecommendationSection(
  title,
  subtitle,
  icon,
  items,
  accent
) {

  return `
    <section style="
      background:#ffffff;
      border:1px solid #e8eaf0;
      border-radius:11px;
      padding:19px;
      margin-top:14px;
    ">

      <div style="
        display:flex;
        align-items:center;
        gap:11px;
        margin-bottom:15px;
      ">

        <div style="
          width:36px;
          height:36px;
          display:flex;
          align-items:center;
          justify-content:center;
          background:#f1edff;
          color:#7047e8;
          border-radius:9px;
          flex-shrink:0;
        ">
          <i class="${icon}"></i>
        </div>

        <div>
          <h4 style="
            margin:0;
            color:#252a3b;
            font-size:15px;
          ">
            ${escapeHtml(title)}
          </h4>

          <p style="
            margin:4px 0 0;
            color:#8a8fa0;
            font-size:12px;
          ">
            ${escapeHtml(subtitle)}
          </p>
        </div>

      </div>

      <div style="
        display:flex;
        flex-direction:column;
        gap:13px;
      ">

        ${items.map((item, index) => `
          <div style="
            display:flex;
            align-items:flex-start;
            gap:12px;
          ">

            <div style="
              min-width:25px;
              height:25px;
              border-radius:50%;
              background:#f2efff;
              color:#6946c6;
              display:flex;
              align-items:center;
              justify-content:center;
              font-size:11px;
              font-weight:700;
            ">
              ${index + 1}
            </div>

            <div style="flex:1;">

              ${item.title ? `
                <div style="
                  color:#30364a;
                  font-size:13px;
                  font-weight:700;
                  line-height:1.5;
                ">
                  ${escapeHtml(item.title)}
                </div>
              ` : ""}

              ${item.detail ? `
                <p style="
                  margin:${item.title ? "4px" : "2px"} 0 0;
                  color:${item.title ? "#687386" : "#30364a"};
                  font-size:13px;
                  line-height:1.7;
                ">
                  ${escapeHtml(item.detail)}
                </p>
              ` : ""}

            </div>

          </div>
        `).join("")}

      </div>

    </section>
  `;
}

/* =====================================================
   5. LATEST DIAGNOSIS CARD
===================================================== */

function renderDiagnosis(report, incident, serviceName, incidentMessage) {

  const output = $("analysisResult");

  if (!output) return;

  const rawRootCause =
    report.root_cause ||
    report.rootCause ||
    report.diagnosis ||
    incident?.root_cause ||
    incidentMessage;

  const rootCause = cleanRootCause(rawRootCause, serviceName);

  const confidence = formatConfidence(
    report.confidence_score ??
    report.confidence ??
    report.score
  );

  const severity =
    report.severity ||
    incident?.severity ||
    "Unknown";

  const service =
    report.service_name ||
    report.service ||
    incident?.service_name ||
    incident?.service ||
    serviceName ||
    "Unknown Service";

  const incidentId =
    incident?.id ||
    report.incident_id ||
    "-";

  const rca = generateRCAContent(
    rootCause,
    incidentMessage,
    service
  );

  // The backend plan is specific to the affected service and the detected
  // evidence; the local templates are only a fallback when it is missing.
  const backendPlan = parseBackendRecommendation(
    report.recommendation || report.recommendations
  );

  if (backendPlan) {
    rca.resolution = backendPlan.resolution;
    if (backendPlan.validation.length) rca.validation = backendPlan.validation;
    if (backendPlan.prevention.length) rca.prevention = backendPlan.prevention;
    if (backendPlan.impact) rca.impact = backendPlan.impact;
  }

  const modelName =
    report.model_name ||
    report.analysis_source ||
    "Backend RCA Engine";

  const evidenceCount =
    report.logs_analyzed ??
    report.logs_count ??
    null;

  const limitedEvidence =
    /incident.only/i.test(String(rawRootCause)) ||
    (evidenceCount !== null && Number(evidenceCount) === 0);

  output.hidden = false;

  output.innerHTML = `

    <div style="
      background:#ffffff;
      border:1px solid #e5e7eb;
      border-radius:14px;
      padding:24px;
      box-shadow:0 4px 16px rgba(15,23,42,0.05);
    ">

      <!-- HEADER -->

      <div style="
        display:flex;
        justify-content:space-between;
        align-items:center;
        flex-wrap:wrap;
        gap:12px;
        margin-bottom:22px;
      ">

        <div>

          <span style="
            color:#6d4be8;
            font-size:11px;
            font-weight:700;
            letter-spacing:1px;
          ">
            AI-POWERED DIAGNOSTICS
          </span>

          <h3 style="
            margin:6px 0 4px;
            color:#172033;
            font-size:21px;
          ">
            <i class="fa-solid fa-brain" style="color:#7047e8;"></i>
            Latest Diagnosis
          </h3>

          <p style="margin:0;color:#788397;font-size:13px;">
            Incident #${escapeHtml(incidentId)}
          </p>

        </div>

        <span style="
          background:#f0ebff;
          color:#6941c6;
          padding:8px 14px;
          border-radius:20px;
          font-size:12px;
          font-weight:700;
        ">
          <i class="fa-solid fa-check-circle"></i>
          Analysis Complete
        </span>

      </div>

      <!-- SUMMARY -->

      <div style="
        display:grid;
        grid-template-columns:repeat(auto-fit,minmax(170px,1fr));
        gap:14px;
        margin-bottom:20px;
      ">

        <div style="
          background:#f8f7ff;
          border:1px solid #ebe7ff;
          border-radius:10px;
          padding:16px;
        ">

          <span style="
            color:#77758a;
            font-size:11px;
            font-weight:700;
          ">
            AFFECTED SERVICE
          </span>

          <div style="
            color:#24243a;
            font-size:15px;
            font-weight:700;
            margin-top:9px;
          ">
            ${escapeHtml(service)}
          </div>

        </div>

        <div style="
          background:#f0faf5;
          border:1px solid #d9f0e3;
          border-radius:10px;
          padding:16px;
        ">

          <span style="
            color:#648473;
            font-size:11px;
            font-weight:700;
          ">
            RCA CONFIDENCE
          </span>

          <div style="
            color:#168653;
            font-size:26px;
            font-weight:800;
            margin-top:5px;
          ">
            ${confidence === null ? "N/A" : `${confidence}%`}
          </div>

          ${
            confidence !== null
              ? `
                <div style="
                  height:6px;
                  background:#dcefe4;
                  border-radius:10px;
                  margin-top:9px;
                  overflow:hidden;
                ">
                  <div style="
                    width:${confidence}%;
                    height:100%;
                    background:#20a36b;
                    border-radius:10px;
                  "></div>
                </div>
              `
              : ""
          }

          <small style="
            display:block;
            color:#829087;
            font-size:11px;
            margin-top:7px;
          ">
            Backend confidence score
          </small>

        </div>

        <div style="
          background:#fff8ed;
          border:1px solid #f7e8ca;
          border-radius:10px;
          padding:16px;
        ">

          <span style="
            color:#947343;
            font-size:11px;
            font-weight:700;
          ">
            SEVERITY
          </span>

          <div style="margin-top:10px;">

            <span style="
              display:inline-block;
              background:#ffe8e8;
              color:#c03939;
              padding:6px 12px;
              border-radius:20px;
              font-size:12px;
              font-weight:700;
            ">
              ${escapeHtml(severity)}
            </span>

          </div>

        </div>

      </div>

      <!-- ROOT CAUSE -->

      <div style="
        border-left:4px solid #7047e8;
        background:#f8f7ff;
        padding:19px;
        border-radius:8px;
        margin-bottom:18px;
      ">

        <h4 style="
          margin:0 0 11px;
          color:#34266b;
          font-size:15px;
        ">
          <i class="fa-solid fa-crosshairs"></i>
          Root Cause Assessment
        </h4>

        <p style="
          margin:0 0 12px;
          color:#34364a;
          font-size:14px;
          line-height:1.8;
        ">
          ${escapeHtml(rootCause)}
        </p>

        <div style="
          display:inline-block;
          background:#ebe5ff;
          color:#6241b5;
          padding:6px 11px;
          border-radius:16px;
          font-size:11px;
          font-weight:700;
        ">
          ${escapeHtml(rca.category)}
        </div>

        <div style="
          margin-top:15px;
          padding-top:13px;
          border-top:1px solid #e7e0ff;
        ">

          <span style="
            color:#6241b5;
            font-size:12px;
            font-weight:700;
          ">
            POTENTIAL SERVICE IMPACT
          </span>

          <p style="
            margin:5px 0 0;
            color:#5c6072;
            font-size:13px;
            line-height:1.7;
          ">
            ${escapeHtml(rca.impact)}
          </p>

        </div>

      </div>

      ${
        limitedEvidence
          ? `
            <div style="
              background:#fff8e8;
              border:1px solid #f2dfb5;
              border-radius:9px;
              padding:14px 16px;
              margin-bottom:18px;
              color:#85652b;
              font-size:13px;
              line-height:1.7;
            ">
              <i class="fa-solid fa-triangle-exclamation"></i>

              <strong>Evidence limitation</strong>

              <p style="margin:5px 0 0;">
                This assessment is based on the incident description.
                Related application logs were not available for confirmation.
                Treat the root cause as a preliminary finding until supporting
                evidence is reviewed.
              </p>

            </div>
          `
          : ""
      }

      <!-- RECOMMENDATIONS -->

      <div style="
        border:1px solid #e8eaf0;
        border-radius:11px;
        padding:19px;
        background:#fafbfe;
      ">

        <div style="margin-bottom:17px;">

          <h4 style="
            margin:0 0 6px;
            color:#20283b;
            font-size:17px;
          ">
            <i class="fa-solid fa-list-check" style="color:#7047e8;"></i>
            Recommended Actions
          </h4>

          <p style="
            color:#81899a;
            font-size:12px;
            margin:0;
            line-height:1.6;
          ">
            Technical recommendations for ${escapeHtml(service)}
          </p>

        </div>

        ${renderRecommendationSection(
          "Resolution Steps",
          "Immediate investigation and corrective actions",
          "fa-solid fa-wrench",
          rca.resolution
        )}

        ${renderRecommendationSection(
          "Validation",
          "Checks to confirm that the issue has been resolved",
          "fa-solid fa-circle-check",
          rca.validation
        )}

        ${renderRecommendationSection(
          "Prevention Strategy",
          "Long-term measures to reduce recurrence",
          "fa-solid fa-shield-halved",
          rca.prevention
        )}

      </div>

      <!-- FOOTER -->

      <div style="
        display:flex;
        justify-content:space-between;
        flex-wrap:wrap;
        gap:10px;
        margin-top:18px;
        color:#81899a;
        font-size:12px;
      ">

        <span>
          <i class="fa-solid fa-microchip"></i>
          Backend engine: ${escapeHtml(modelName)}
        </span>

        ${
          evidenceCount !== null
            ? `
              <span>
                <i class="fa-solid fa-file-lines"></i>
                Logs analyzed: ${escapeHtml(evidenceCount)}
              </span>
            `
            : ""
        }

      </div>

      <p style="
        margin:14px 0 0;
        color:#81899a;
        font-size:12px;
        line-height:1.7;
      ">
        <i class="fa-solid fa-circle-info"></i>
        These recommendations are diagnostic guidance. Validate the findings
        against application logs, metrics and traces before applying changes.
      </p>

    </div>
  `;
}

/* =====================================================
   6. INCIDENT SERVICE MAPPING
===================================================== */

async function fetchIncidentServiceMap() {

  const response = await fetch(`${window.API_URL}/incidents`);

  if (!response.ok) {
    throw new Error(
      `Incident details request failed: ${response.status}`
    );
  }

  const payload = await response.json();

  const incidents = getArray(payload, [
    "incidents",
    "findings"
  ]);

  const serviceMap = new Map();

  incidents.forEach((incident) => {

    if (incident.id === undefined || incident.id === null) return;

    serviceMap.set(
      String(incident.id),
      incident.service_name ||
      incident.service ||
      "-"
    );

  });

  return serviceMap;
}

/* =====================================================
   7. PREVIOUS RCA FINDINGS
===================================================== */

async function refreshIncidentTable() {

  const table = $("incidentsBody");
  const refreshButton = $("refreshIncidents");

  if (!table) return;

  if (refreshButton) {

    refreshButton.disabled = true;

    refreshButton.innerHTML =
      '<i class="fa-solid fa-spinner fa-spin"></i> Refreshing...';

  }

  table.innerHTML = `
    <tr>
      <td colspan="5" style="text-align:center;padding:22px;">
        <i class="fa-solid fa-spinner fa-spin"></i>
        Loading RCA findings...
      </td>
    </tr>
  `;

  try {

    const [reportsResponse, serviceMap] = await Promise.all([
      fetch(`${window.API_URL}/reports`),
      fetchIncidentServiceMap()
    ]);

    if (!reportsResponse.ok) {
      throw new Error(
        `Reports request failed: ${reportsResponse.status}`
      );
    }

    const reportsPayload = await reportsResponse.json();

    const reports = getArray(reportsPayload, [
      "reports",
      "findings"
    ]);

    if (!reports.length) {

      table.innerHTML = `
        <tr>
          <td colspan="5" style="text-align:center;padding:22px;">
            No saved RCA reports are available yet.
          </td>
        </tr>
      `;

      return;
    }

    table.innerHTML = reports.slice(0, 25).map((report) => {

      const confidence = formatConfidence(
        report.confidence_score ??
        report.confidence
      );

      const incidentId =
        report.incident_id ??
        report.incidentId ??
        report.id ??
        "-";

      const service =
        report.service_name ||
        report.service ||
        serviceMap.get(String(incidentId)) ||
        "-";

      const rootCause = cleanRootCause(report.root_cause);

      return `
        <tr>

          <td>
            <strong>#${escapeHtml(incidentId)}</strong>
          </td>

          <td>
            ${escapeHtml(service)}
          </td>

          <td style="min-width:220px;line-height:1.6;">
            ${escapeHtml(rootCause)}
          </td>

          <td>
            <span style="
              display:inline-block;
              background:#eaf8f0;
              color:#168653;
              padding:5px 10px;
              border-radius:20px;
              font-size:12px;
              font-weight:700;
            ">
              ${confidence === null ? "N/A" : `${confidence}%`}
            </span>
          </td>

          <td>
            ${escapeHtml(formatDate(
              report.generated_at ||
              report.created_at ||
              report.created
            ))}
          </td>

        </tr>
      `;

    }).join("");

  } catch (error) {

    console.error("Unable to refresh RCA reports:", error);

    table.innerHTML = `
      <tr>
        <td colspan="5"
            style="text-align:center;padding:22px;color:#c03939;">
          <i class="fa-solid fa-circle-exclamation"></i>
          Unable to load RCA findings. Check the backend connection.
        </td>
      </tr>
    `;

  } finally {

    if (refreshButton) {

      refreshButton.disabled = false;

      refreshButton.innerHTML =
        '<i class="fa-solid fa-rotate"></i> Refresh';

    }

  }
}

/* =====================================================
   8. ANALYZE INCIDENT
===================================================== */

async function analyzeIncident() {

  const output = $("analysisResult");
  const button = $("analyzeIncident");

  const service =
    $("incidentService")?.value || "Payment Service";

  const message =
    $("incidentMessage")?.value?.trim() ||
    "Database connection timeout";

  if (!output || !button) return;

  button.disabled = true;

  button.innerHTML =
    '<i class="fa-solid fa-spinner fa-spin"></i> Analyzing...';

  output.hidden = false;

  output.innerHTML = `
    <div style="
      padding:25px;
      text-align:center;
      background:#ffffff;
      border-radius:12px;
      border:1px solid #e5e7eb;
    ">

      <i class="fa-solid fa-spinner fa-spin"
         style="font-size:25px;color:#7047e8;"></i>

      <h3 style="color:#24243a;margin-bottom:6px;">
        Analyzing Incident
      </h3>

      <p style="color:#81899a;">
        Investigating the incident and preparing diagnostic recommendations...
      </p>

    </div>
  `;

  try {

    const incidentPayload = {
      service_name: service.toLowerCase().replace(/\s+/g, "-"),
      severity: "High",
      root_cause: message,
      status: "OPEN"
    };

    /* CREATE INCIDENT */

    const createResponse = await fetch(
      `${window.API_URL}/incidents`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json"
        },
        body: JSON.stringify(incidentPayload)
      }
    );

    if (!createResponse.ok) {

      const errorText = await createResponse.text();

      throw new Error(
        `Incident creation failed (${createResponse.status}): ${errorText}`
      );

    }

    const createResult = await createResponse.json();

    const createData = getData(createResult);

    const incident =
      createData?.incident ||
      createData?.data?.incident ||
      createResult?.incident ||
      (createData?.id ? createData : null);

    if (!incident?.id) {
      throw new Error("No incident was returned from the backend.");
    }

    /* RUN BACKEND RCA */

    const analysisResponse = await fetch(
      `${window.API_URL}/incidents/${incident.id}/analyze`,
      {
        method: "POST",
        headers: {
          Accept: "application/json"
        }
      }
    );

    
if (!analysisResponse.ok) {
    const errorText = await analysisResponse.text();

    throw new Error(
        `RCA analysis failed (${analysisResponse.status}): ${errorText}`
    );
}

const analysisResult = await analysisResponse.json();

const data = getData(analysisResult);

const report =
    data?.report ||
    data?.result ||
    analysisResult?.report ||
    data;

/* DISPLAY DIAGNOSIS */

renderDiagnosis(
    report || {},
    incident,
    service,
    message
);

/* UPDATE HISTORY */

await refreshIncidentTable();

} catch (error) {

    console.error("RCA analysis failed:", error);

    output.hidden = false;

    output.innerHTML = `
      <div style="
        background:#fff4f4;
        border:1px solid #f3cccc;
        border-radius:12px;
        padding:20px;
        color:#b83232;
      ">

        <h4>
          <i class="fa-solid fa-circle-exclamation"></i>
          Unable to complete RCA analysis
        </h4>

        <p>
          ${escapeHtml(error.message || "Please check the backend and try again.")}
        </p>

      </div>
    `;

} finally {

    button.disabled = false;

    button.innerHTML =
      '<i class="fa-solid fa-brain"></i> Analyze Incident';

}
}


/* =====================================================
   9. PAGE INITIALIZATION
===================================================== */

window.addEventListener("DOMContentLoaded", () => {

  refreshIncidentTable();

  $("analyzeIncident")?.addEventListener(
    "click",
    analyzeIncident
  );

  $("refreshIncidents")?.addEventListener(
    "click",
    refreshIncidentTable
  );

});