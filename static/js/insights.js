/**
 * Hope Bridge — Platform Insights charts (Chart.js 4)
 * All data sourced from #insights-data JSON (live DB aggregates).
 */
(function () {
  function onReady(fn) {
    if (document.readyState !== "loading") fn();
    else document.addEventListener("DOMContentLoaded", fn);
  }

  function waitForChart(fn, attempt) {
    if (typeof Chart !== "undefined") {
      fn();
      return;
    }
    if (attempt > 60) return;
    setTimeout(function () {
      waitForChart(fn, attempt + 1);
    }, 100);
  }

  onReady(function () {
    var dataEl = document.getElementById("insights-data");
    if (!dataEl) return;

    waitForChart(function () {
      /* Defer until slide-up animations finish so containers have real dimensions */
      setTimeout(initInsights, 650);
    }, 0);
  });

  function initInsights() {
    var dataEl = document.getElementById("insights-data");
    if (!dataEl || typeof Chart === "undefined") return;

    var insights;
    try {
      insights = JSON.parse(dataEl.textContent);
    } catch (e) {
      console.error("Insights: invalid JSON payload", e);
      return;
    }

    var palette = {
      primary: "#0d6b5c",
      primaryLight: "#2a9d8f",
      accent: "#e8a317",
      danger: "#b42318",
      success: "#067647",
      muted: "#5c726c",
      teal: "#12836f",
    };

    Chart.defaults.font.family = "'Segoe UI', system-ui, sans-serif";
    Chart.defaults.color = "#5c726c";
    Chart.defaults.plugins.tooltip.backgroundColor = "rgba(26, 46, 42, 0.92)";
    Chart.defaults.plugins.tooltip.padding = 12;
    Chart.defaults.plugins.tooltip.cornerRadius = 8;
    Chart.defaults.animation.duration = 900;

    var charts = [];

    function asArray(value) {
      return Array.isArray(value) ? value : [];
    }

    var govBreakdown = asArray(insights.governorate_breakdown);
    var riskDistribution = asArray(insights.risk_distribution);
    var workflowFunnel = asArray(insights.workflow_funnel);
    var intakeTimeline = asArray(insights.intake_timeline);
    var attendanceByGov = asArray(insights.attendance_by_governorate);
    var activityByType = asArray(insights.activity_by_type);
    insights.kpis = insights.kpis || {};

    /* —— KPI count-up (run first so a chart error never leaves zeros) —— */
    function animateValue(el, target, decimals, suffix) {
      var duration = 1200;
      var start = performance.now();
      suffix = suffix || "";
      el.textContent = decimals ? "0." + "0".repeat(decimals) : "0";

      function tick(now) {
        var progress = Math.min((now - start) / duration, 1);
        var eased = 1 - Math.pow(1 - progress, 3);
        var current = target * eased;
        el.textContent =
          (decimals ? current.toFixed(decimals) : Math.round(current)) + suffix;
        if (progress < 1) requestAnimationFrame(tick);
      }
      requestAnimationFrame(tick);
    }

    document.querySelectorAll(".hb-insight-kpi-value[data-target]").forEach(function (el) {
      var target = parseFloat(el.dataset.target, 10);
      var decimals = parseInt(el.dataset.decimals || "0", 10);
      var suffix = el.dataset.suffix || "";
      if (!Number.isNaN(target)) animateValue(el, target, decimals, suffix);
    });

    var govLabels = govBreakdown.map(function (g) {
      return g.label;
    });
    var govTotals = govBreakdown.map(function (g) {
      return g.total;
    });
    var govHigh = govBreakdown.map(function (g) {
      return g.high_risk;
    });

    function casesUrlForGov(index) {
      var g = govBreakdown[index];
      if (!g || !g.code) return null;
      return "/cases/?governorate=" + encodeURIComponent(g.code);
    }

    /* —— Governorates (grouped bar) —— */
    var govCanvas = document.getElementById("chart-governorates");
    if (govCanvas) {
      charts.push(
        new Chart(govCanvas, {
          type: "bar",
          data: {
            labels: govLabels,
            datasets: [
              {
                label: "Total cases",
                data: govTotals,
                backgroundColor: palette.primaryLight,
                borderRadius: 6,
                hoverBackgroundColor: palette.primary,
              },
              {
                label: "High concern",
                data: govHigh,
                backgroundColor: palette.danger,
                borderRadius: 6,
                hoverBackgroundColor: "#8a1c12",
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: "index", intersect: false },
            onClick: function (_evt, elements) {
              if (!elements.length) return;
              var url = casesUrlForGov(elements[0].index);
              if (url) window.location.href = url;
            },
            plugins: {
              legend: {
                position: "top",
                labels: { usePointStyle: true, padding: 16 },
              },
              tooltip: {
                callbacks: {
                  afterBody: function (ctx) {
                    var i = ctx[0].dataIndex;
                    var g = govBreakdown[i];
                    if (!g) return [];
                    return [
                      "Open: " + g.open,
                      "Avg risk: " + g.avg_risk_score + "/100",
                      "Share: " + g.share_pct + "%",
                      "Click to view cases →",
                    ];
                  },
                },
              },
            },
            scales: {
              x: { grid: { display: false } },
              y: { beginAtZero: true, ticks: { stepSize: 1 } },
            },
          },
        })
      );
    }

    /* —— Risk doughnut —— */
    var riskCanvas = document.getElementById("chart-risk");
    if (riskCanvas) {
      charts.push(
        new Chart(riskCanvas, {
          type: "doughnut",
          data: {
            labels: riskDistribution.map(function (r) {
              return r.label;
            }),
            datasets: [
              {
                data: riskDistribution.map(function (r) {
                  return r.count;
                }),
                backgroundColor: riskDistribution.map(function (r) {
                  return r.color;
                }),
                borderWidth: 0,
                hoverOffset: 12,
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: "62%",
            plugins: {
              legend: { display: false },
              tooltip: {
                callbacks: {
                  label: function (ctx) {
                    var total = insights.kpis.total_cases || 1;
                    var pct = ((ctx.raw / total) * 100).toFixed(1);
                    return " " + ctx.label + ": " + ctx.raw + " (" + pct + "%)";
                  },
                },
              },
            },
          },
        })
      );
    }

    /* —— Workflow horizontal bar —— */
    var workflowCanvas = document.getElementById("chart-workflow");
    if (workflowCanvas) {
      charts.push(
        new Chart(workflowCanvas, {
          type: "bar",
          data: {
            labels: workflowFunnel.map(function (w) {
              return w.label;
            }),
            datasets: [
              {
                label: "Cases",
                data: workflowFunnel.map(function (w) {
                  return w.count;
                }),
                backgroundColor: [
                  palette.muted,
                  palette.primaryLight,
                  palette.primary,
                  palette.accent,
                  palette.teal,
                  palette.success,
                ],
                borderRadius: 6,
              },
            ],
          },
          options: {
            indexAxis: "y",
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
              legend: { display: false },
              tooltip: {
                callbacks: {
                  label: function (ctx) {
                    var pct = insights.kpis.total_cases
                      ? ((ctx.raw / insights.kpis.total_cases) * 100).toFixed(1)
                      : 0;
                    return " " + ctx.raw + " cases (" + pct + "% of total)";
                  },
                },
              },
            },
            scales: {
              x: {
                beginAtZero: true,
                grid: { color: "rgba(212, 224, 220, 0.5)" },
              },
              y: { grid: { display: false } },
            },
          },
        })
      );
    }

    /* —— Monthly intakes line —— */
    var intakesCanvas = document.getElementById("chart-intakes");
    if (intakesCanvas) {
      charts.push(
        new Chart(intakesCanvas, {
          type: "line",
          data: {
            labels: intakeTimeline.map(function (m) {
              return m.month;
            }),
            datasets: [
              {
                label: "New cases",
                data: intakeTimeline.map(function (m) {
                  return m.count;
                }),
                borderColor: palette.primary,
                backgroundColor: "rgba(13, 107, 92, 0.12)",
                fill: true,
                tension: 0.35,
                pointRadius: 5,
                pointHoverRadius: 8,
                pointBackgroundColor: palette.primary,
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
              x: { grid: { display: false } },
              y: { beginAtZero: true, ticks: { stepSize: 1 } },
            },
          },
        })
      );
    }

    /* —— Attendance by governorate —— */
    var attendanceCanvas = document.getElementById("chart-attendance");
    if (attendanceCanvas && attendanceByGov.length) {
      charts.push(
        new Chart(attendanceCanvas, {
          type: "bar",
          data: {
            labels: attendanceByGov.map(function (a) {
              return a.label;
            }),
            datasets: [
              {
                label: "Avg attendance %",
                data: attendanceByGov.map(function (a) {
                  return a.value;
                }),
                backgroundColor: attendanceByGov.map(function (a) {
                  return a.value < 70
                    ? palette.danger
                    : a.value < 80
                      ? palette.accent
                      : palette.success;
                }),
                borderRadius: 6,
              },
            ],
          },
          options: {
            indexAxis: "y",
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
              legend: { display: false },
              tooltip: {
                callbacks: {
                  label: function (ctx) {
                    return " Average attendance: " + ctx.raw + "%";
                  },
                  afterLabel: function (ctx) {
                    return ctx.raw < 70
                      ? " Below 70% threshold"
                      : " Within acceptable range";
                  },
                },
              },
            },
            scales: {
              x: {
                min: 0,
                max: 100,
                grid: { color: "rgba(212, 224, 220, 0.5)" },
              },
              y: { grid: { display: false } },
            },
          },
        })
      );
    }

    /* —— Activity by type —— */
    var activityCanvas = document.getElementById("chart-activity");
    if (activityCanvas && activityByType.length) {
      charts.push(
        new Chart(activityCanvas, {
          type: "bar",
          data: {
            labels: activityByType.map(function (a) {
              return a.label;
            }),
            datasets: [
              {
                label: "Events (30 days)",
                data: activityByType.map(function (a) {
                  return a.count;
                }),
                backgroundColor: palette.primaryLight,
                borderRadius: 6,
                hoverBackgroundColor: palette.primary,
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
              x: {
                grid: { display: false },
                ticks: { maxRotation: 45, minRotation: 25, font: { size: 10 } },
              },
              y: { beginAtZero: true, ticks: { stepSize: 1 } },
            },
          },
        })
      );
    }

    /* Resize after layout settles (fixes zero-size canvas on animated cards) */
    function resizeAll() {
      charts.forEach(function (chart) {
        chart.resize();
      });
    }
    window.addEventListener("load", resizeAll);
    window.addEventListener("resize", resizeAll);
    requestAnimationFrame(resizeAll);
  }
})();
