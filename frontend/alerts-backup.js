<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>AI-RCA | Alerts</title>
  <link rel="stylesheet" href="style.css">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.7.2/css/all.min.css">
</head>
<body>
<div class="dashboard">
  <aside class="sidebar">
    <a class="brand" href="index.html"><div class="brand-icon"><i class="fa-solid fa-layer-group"></i></div><div><h2>AI-RCA</h2><p>Smarter Logs<br>Healthier Systems</p></div></a>
    <nav class="navigation">

      <a href="index.html" class="nav-link"><i class="fa-solid fa-house"></i><span>Dashboard</span></a>
      <a href="logs.html" class="nav-link"><i class="fa-solid fa-list"></i><span>Logs</span></a>
      <a href="rca.html" class="nav-link"><i class="fa-solid fa-diagram-project"></i><span>RCA Analysis</span></a>
      <a href="service.html" class="nav-link"><i class="fa-solid fa-server"></i><span>Services</span></a>
      <a href="alerts.html" class="nav-link active"><i class="fa-regular fa-bell"></i><span>Alerts</span></a>
      <a href="reports.html" class="nav-link"><i class="fa-regular fa-file-lines"></i><span>Reports</span></a>
      <a href="settings.html" class="nav-link"><i class="fa-solid fa-gear"></i><span>Settings</span></a>
    </nav>
    <div class="sidebar-footer"><p class="tagline">“Turn logs<br>into solutions”</p><i class="fa-solid fa-brain footer-icon"></i><small>AI-RCA v1.0</small></div>
  </aside>
  <main class="main-content">
    <header class="topbar">

      <h1>Alerts</h1>

<ul>

<li>Database Timeout</li>

<li>JWT Failure</li>

<li>High CPU Usage</li>

</ul>
      <div class="page-heading"><h1><span>System</span> Alerts</h1><p>Review errors and warnings detected in application logs.</p></div>
      <div class="header-actions"><a class="health-badge" href="service.html"><span class="health-dot"></span>System Health</a><a class="icon-button" href="alerts.html" aria-label="Notifications"><i class="fa-regular fa-bell"></i></a><div class="profile"><div class="avatar"><i class="fa-solid fa-user"></i></div><span>Admin</span><i class="fa-solid fa-chevron-down"></i></div></div>
    </header>
    <section class="dashboard-content">
      <div class="welcome-panel"><i class="fa-solid fa-bell"></i><h2>Alerts & Notifications</h2><p>Errors and warnings from the latest backend log data.</p></div>
    </section>
    <section class="panel">
      <div class="panel-header"><div class="panel-title"><span class="panel-icon alerts-icon"><i class="fa-solid fa-triangle-exclamation"></i></span><div><h3>Recent Alerts</h3><p>Automatically refreshed every 30 seconds</p></div></div><a href="logs.html" class="view-all-btn">Open Logs <i class="fa-solid fa-arrow-right"></i></a></div>
      <div class="alert-list"><p>Loading alerts...</p></div>
    </section>
    <section class="panel">
      <div class="panel-header"><div class="panel-title"><i class="fa-solid fa-circle-info"></i><div><h3>Investigate an Alert</h3><p>Review the underlying logs or run root cause analysis.</p></div></div></div>
      <div class="rca-footer"><p>Alert entries are derived from error and warning log records; they are not yet a separate alert-management system.</p><div><a class="view-all-btn" href="logs.html">Search Logs</a> <a class="view-all-btn" href="rca.html">Analyze Incident</a></div></div>
    </section>
  </main>
</div>
<script src="script-v2.js"></script>
<script src="alerts.js"></script>

</body>
</html>