/* Personal AI Ops — Laboratorio interactivo local (0 dependencias, 0 red) */

(function () {
  "use strict";

  // 1. Tema claro / oscuro
  var root = document.documentElement;
  var themeBtn = document.getElementById("theme-toggle");

  function currentTheme() {
    var explicit = root.getAttribute("data-theme");
    if (explicit === "dark" || explicit === "light") return explicit;
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches
      ? "dark"
      : "light";
  }

  function updateThemeLabel() {
    if (!themeBtn) return;
    themeBtn.textContent = currentTheme() === "dark" ? "Modo claro" : "Modo oscuro";
  }

  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      var next = currentTheme() === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      updateThemeLabel();
    });
    updateThemeLabel();
  }

  // 2. Copiar comando rápido
  var copyBtn = document.getElementById("copy-cmd");
  var cmdText = document.getElementById("quick-cmd-text");
  if (copyBtn && cmdText) {
    copyBtn.addEventListener("click", function () {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(cmdText.textContent.trim()).then(function () {
          copyBtn.textContent = "Copiado";
          setTimeout(function () {
            copyBtn.textContent = "Copiar";
          }, 1600);
        });
      }
    });
  }

  // 3. Pestañas del laboratorio
  var tabs = document.querySelectorAll('[role="tab"]');
  tabs.forEach(function (tab) {
    tab.addEventListener("click", function () {
      tabs.forEach(function (other) {
        var active = other === tab;
        other.setAttribute("aria-selected", active ? "true" : "false");
        var panel = document.getElementById(other.getAttribute("aria-controls"));
        if (panel) panel.hidden = !active;
      });
    });
  });

  // 4. Simulador A: Parte tri-estado + frescura (espejo de scripts/status_triage.py)
  var triageState = {
    "servidor-api": "failed",
    "versiones-cli": "stale",
    "sensor-remoto": "unknown",
    "backup-nucleo": "ok",
  };

  var TRIAGE_META = {
    "backup-nucleo": {
      ok: "completado y verificado (hace 3.2h)",
      failed: "PRAGMA integrity_check != ok en snapshot SQLite",
      stale: "dato desfasado (61.0h > 48h): último backup antiguo",
      unknown: "sin registro reciente en latest.log",
    },
    "servidor-api": {
      ok: "HTTP 200 (ok=true) en 127.0.0.1:8100/health",
      failed: "sin respuesta en 127.0.0.1:8100/health (simulación)",
      stale: "dato desfasado (30.0h > 24h): última sonda antigua",
      unknown: "timeout de sonda tras 5s (no confirmado)",
    },
    "versiones-cli": {
      ok: "3 CLIs comprobados contra fuentes oficiales",
      failed: "binario local no encontrado en PATH",
      stale: "dato desfasado (247.0h > 168h): chequeo antiguo",
      unknown: "fuente remota HTTP 503 (no verificado)",
    },
    "sensor-remoto": {
      ok: "heartbeat recibido hace 2 min",
      failed: "pérdida de señal confirmada > 20 min",
      stale: "dato desfasado (4.5h > 1h): lectura caducada",
      unknown: "valor no estándar -> pasa a SIN VERIFICAR",
    },
  };

  var STATE_ORDER = { FALLO: 0, "SIN VERIFICAR": 1, OK: 2 };

  function mapTriState(raw) {
    if (raw === "failed") return "FALLO";
    if (raw === "ok") return "OK";
    return "SIN VERIFICAR";
  }

  function renderTriage() {
    var out = document.getElementById("triage-output");
    if (!out) return;

    var rows = Object.keys(triageState).map(function (name) {
      var raw = triageState[name];
      var tri = mapTriState(raw);
      return {
        name: name,
        tri: tri,
        detail: (TRIAGE_META[name] && TRIAGE_META[name][raw]) || "sin detalle",
      };
    });

    rows.sort(function (a, b) {
      var d = STATE_ORDER[a.tri] - STATE_ORDER[b.tri];
      return d !== 0 ? d : a.name.localeCompare(b.name);
    });

    var counts = { FALLO: 0, "SIN VERIFICAR": 0, OK: 0 };
    var html = rows
      .map(function (r) {
        counts[r.tri] += 1;
        var cls =
          r.tri === "FALLO"
            ? "badge-fail"
            : r.tri === "SIN VERIFICAR"
              ? "badge-unv"
              : "badge-ok";
        return (
          '<div><span class="badge ' +
          cls +
          '">[' +
          r.tri +
          "]</span><strong>" +
          r.name +
          "</strong> — " +
          r.detail +
          "</div>"
        );
      })
      .join("");

    html +=
      '<div class="summary-line">Resumen: ' +
      counts.FALLO +
      " fallo(s), " +
      counts["SIN VERIFICAR"] +
      " sin verificar, " +
      counts.OK +
      " ok.</div>";

    out.innerHTML = html;
  }

  document.querySelectorAll("[data-check][data-state]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var check = btn.getAttribute("data-check");
      var state = btn.getAttribute("data-state");
      triageState[check] = state;
      document
        .querySelectorAll('[data-check="' + check + '"]')
        .forEach(function (sibling) {
          sibling.setAttribute("aria-pressed", sibling === btn ? "true" : "false");
        });
      renderTriage();
    });
  });

  renderTriage();

  // 5. Simulador B: Asistente Pre-flight de tareas y modelos (espejo de agents/implementador.md)
  var pfTask = "implementacion";
  var pfThread = "nuevo";

  var PF_PROFILES = {
    mecanica: {
      role: "Implementador",
      tier: "Rápido · bajo reasoning (*-free / *-flash / *-fast)",
      why: "Prioriza latencia mínima y bajo coste en renombres, formato o docs.",
      tool: "Un solo turno acotado + git diff antes de commitear.",
    },
    implementacion: {
      role: "Implementador",
      tier: "Titular equilibrado (calidad / coste)",
      why: "Ideal para features acotadas, refactors normales y tests unitarios.",
      tool: "Implementar + pasar suite de tests + skill repo-ship.",
    },
    debugging: {
      role: "Implementador (escala a Arquitecto si entra en bucle)",
      tier: "Top en coding y herramientas",
      why: "Prioriza precisión y uso de herramientas sobre velocidad.",
      tool: "Reproducir con test mínimo; si exige rediseño, checkpoint y relevo.",
    },
    ui: {
      role: "Arquitecto / modelo con visión explícita",
      tier: "Modelo multimodal con soporte real de imágenes",
      why: "Evita que modelos sin visión alucinen sobre capturas o maquetas.",
      tool: "Proponer alternativas visuales -> implementar tras aprobación.",
    },
    operacion: {
      role: "Script determinista (0 tokens / 0 créditos)",
      tier: "Sin modelo (Python stdlib + timer systemd)",
      why: "Salud, backups, heartbeat y vigilancia no deben consumir créditos de IA.",
      tool: "scripts/run_job.py + scripts/check_host.py / verify_backup_restore.py.",
    },
  };

  var PF_THREADS = {
    nuevo: {
      action: "Abrir hilo limpio con el tier recomendado",
      detail: "Eliges el modelo una vez al inicio y mantienes contexto limpio.",
    },
    misma: {
      action: "Mantener el hilo y el mismo modelo",
      detail: "Conservas el prompt cache (ahorro masivo en lecturas) y evitas recargas en frío.",
    },
    largo: {
      action: "Cortar con skill relevo y abrir hilo nuevo",
      detail: "Evitas degradación de atención (context rot) transfiriendo solo Git, decisiones y siguiente paso.",
    },
  };

  function renderPreflight() {
    var box = document.getElementById("pf-output");
    if (!box) return;
    var p = PF_PROFILES[pfTask] || PF_PROFILES.implementacion;
    var t = PF_THREADS[pfThread] || PF_THREADS.nuevo;

    var threadAction =
      pfTask === "operacion"
        ? "No abrir conversación de chat: programar timer determinista"
        : t.action;
    var threadDetail =
      pfTask === "operacion"
        ? "Solo envía aviso a Telegram/móvil si falla o hay señal nueva."
        : t.detail;

    box.innerHTML =
      '<div class="pf-metric"><div class="pf-metric-k">Rol recomendado</div><div class="pf-metric-v">' +
      p.role +
      '</div><div class="pf-metric-d">' +
      p.why +
      '</div></div>' +
      '<div class="pf-metric"><div class="pf-metric-k">Nivel de modelo</div><div class="pf-metric-v">' +
      p.tier +
      '</div></div>' +
      '<div class="pf-metric"><div class="pf-metric-k">Disciplina de hilo y caché</div><div class="pf-metric-v">' +
      threadAction +
      '</div><div class="pf-metric-d">' +
      threadDetail +
      '</div></div>' +
      '<div class="pf-metric"><div class="pf-metric-k">Pieza del kit sugerida</div><div class="pf-metric-v">' +
      p.tool +
      "</div></div>";
  }

  document.querySelectorAll("[data-pf-task]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      pfTask = btn.getAttribute("data-pf-task");
      document.querySelectorAll("[data-pf-task]").forEach(function (s) {
        s.setAttribute("aria-pressed", s === btn ? "true" : "false");
      });
      renderPreflight();
    });
  });

  document.querySelectorAll("[data-pf-thread]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      pfThread = btn.getAttribute("data-pf-thread");
      document.querySelectorAll("[data-pf-thread]").forEach(function (s) {
        s.setAttribute("aria-pressed", s === btn ? "true" : "false");
      });
      renderPreflight();
    });
  });

  renderPreflight();
})();
