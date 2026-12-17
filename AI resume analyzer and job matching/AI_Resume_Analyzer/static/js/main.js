/**
 * Client-side UI Helpers:
 * - Three.js Multi-Color 3D AI Core + Orbital Rings + Global 3D Particle Mesh
 * - Interactive 3D Perspective Card Tilt
 * - Drag & Drop PDF Upload Validation
 * - Chart.js Multi-Color Analytics (Bar, Radar, Doughnut, Horizontal Job Match)
 */

document.addEventListener("DOMContentLoaded", () => {
  init3DAnimations();
  init3DTiltCards();
  initDropzone();
  initCharts();
});

/* ==========================================================================
   1. 3D WebGL Multi-Color AI Core & Global 3D Particle Network
   ========================================================================== */
function init3DAnimations() {
  if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    return;
  }

  const mouse = { x: 0, y: 0 };
  window.addEventListener("mousemove", (e) => {
    mouse.x = (e.clientX / window.innerWidth) * 2 - 1;
    mouse.y = -(e.clientY / window.innerHeight) * 2 + 1;
  });

  // Hero 3D Multi-Color Neural Core (Landing Page)
  const heroCanvas = document.getElementById("hero3dCanvas");
  if (heroCanvas && typeof THREE !== "undefined") {
    try {
      const heroSection = heroCanvas.parentElement;
      const width = heroSection.clientWidth || window.innerWidth;
      const height = heroSection.clientHeight || 480;

      const scene = new THREE.Scene();
      const camera = new THREE.PerspectiveCamera(55, width / height, 0.1, 100);
      camera.position.z = 7.4;

      const renderer = new THREE.WebGLRenderer({ canvas: heroCanvas, alpha: true, antialias: true });
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      renderer.setSize(width, height, false);

      const coreGroup = new THREE.Group();
      coreGroup.position.set(2.35, 0.1, 0);
      scene.add(coreGroup);

      // 1. Cyan Wireframe Outer Icosahedron
      const icoMesh = new THREE.Mesh(
        new THREE.IcosahedronGeometry(2.3, 1),
        new THREE.MeshBasicMaterial({ color: 0x38bdf8, wireframe: true, transparent: true, opacity: 0.28 })
      );
      coreGroup.add(icoMesh);

      // 2. Violet Counter-Rotating Inner Octahedron
      const innerOct = new THREE.Mesh(
        new THREE.OctahedronGeometry(1.35, 1),
        new THREE.MeshBasicMaterial({ color: 0xc084fc, wireframe: true, transparent: true, opacity: 0.34 })
      );
      coreGroup.add(innerOct);

      // 3. Dual Multi-Color Orbital Rings (Emerald + Pink)
      const ring1 = new THREE.Mesh(
        new THREE.TorusGeometry(2.85, 0.03, 12, 96),
        new THREE.MeshBasicMaterial({ color: 0x34d399, transparent: true, opacity: 0.45 })
      );
      ring1.rotation.x = Math.PI / 3;
      coreGroup.add(ring1);

      const ring2 = new THREE.Mesh(
        new THREE.TorusGeometry(3.2, 0.025, 12, 96),
        new THREE.MeshBasicMaterial({ color: 0xf472b6, transparent: true, opacity: 0.38 })
      );
      ring2.rotation.y = Math.PI / 4;
      coreGroup.add(ring2);

      // 4. Multi-Color 3D Particle Cloud (320 nodes)
      const count = 320;
      const positions = new Float32Array(count * 3);
      const colors = new Float32Array(count * 3);
      const palette = [
        new THREE.Color(0x38bdf8), // Cyan
        new THREE.Color(0xa855f7), // Purple
        new THREE.Color(0x34d399), // Emerald
        new THREE.Color(0xf472b6), // Pink
        new THREE.Color(0xfbbf24), // Amber
      ];

      for (let i = 0; i < count; i++) {
        positions[i * 3] = (Math.random() - 0.5) * 15;
        positions[i * 3 + 1] = (Math.random() - 0.5) * 9;
        positions[i * 3 + 2] = (Math.random() - 0.5) * 7;
        const c = palette[i % palette.length];
        colors[i * 3] = c.r;
        colors[i * 3 + 1] = c.g;
        colors[i * 3 + 2] = c.b;
      }

      const partGeo = new THREE.BufferGeometry();
      partGeo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
      partGeo.setAttribute("color", new THREE.BufferAttribute(colors, 3));
      const particles = new THREE.Points(
        partGeo,
        new THREE.PointsMaterial({ size: 0.075, vertexColors: true, transparent: true, opacity: 0.85 })
      );
      scene.add(particles);

      window.addEventListener("resize", () => {
        const w = heroSection.clientWidth || window.innerWidth;
        const h = heroSection.clientHeight || 480;
        camera.aspect = w / h;
        camera.updateProjectionMatrix();
        renderer.setSize(w, h, false);
      });

      const animateHero = () => {
        requestAnimationFrame(animateHero);
        icoMesh.rotation.x += 0.0032;
        icoMesh.rotation.y += 0.0048;
        innerOct.rotation.x -= 0.0045;
        innerOct.rotation.y -= 0.0035;
        ring1.rotation.z += 0.006;
        ring1.rotation.y += 0.002;
        ring2.rotation.z -= 0.005;
        ring2.rotation.x += 0.0025;
        particles.rotation.y += 0.0012;

        camera.position.x += (mouse.x * 0.65 - camera.position.x) * 0.045;
        camera.position.y += (mouse.y * 0.4 - camera.position.y) * 0.045;
        camera.lookAt(0.75, 0, 0);
        renderer.render(scene, camera);
      };
      animateHero();
    } catch (_err) {
      // Graceful fallback if WebGL is disabled
    }
  }

  // Global Subtle Multi-Color 3D Particle Network (All Pages)
  const bgCanvas = document.getElementById("bg3dCanvas");
  if (bgCanvas) {
    initAmbient3DBackground(bgCanvas, mouse);
  }
}

function initAmbient3DBackground(canvas, mouse) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  let width = (canvas.width = window.innerWidth);
  let height = (canvas.height = window.innerHeight);

  window.addEventListener("resize", () => {
    width = canvas.width = window.innerWidth;
    height = canvas.height = window.innerHeight;
  });

  const colors = [
    "rgba(37, 99, 235, ",   // Blue
    "rgba(139, 92, 246, ",  // Purple
    "rgba(6, 182, 212, ",   // Cyan
    "rgba(16, 185, 129, ",  // Emerald
    "rgba(236, 72, 153, ",  // Pink
  ];

  const nodes = Array.from({ length: 48 }, (_, idx) => ({
    x: (Math.random() - 0.5) * 1450,
    y: (Math.random() - 0.5) * 950,
    z: Math.random() * 620 + 140,
    vx: (Math.random() - 0.5) * 0.45,
    vy: (Math.random() - 0.5) * 0.45,
    vz: (Math.random() - 0.5) * 0.6,
    colorPrefix: colors[idx % colors.length],
  }));

  const focalLength = 420;

  function render() {
    ctx.clearRect(0, 0, width, height);
    const projected = [];

    for (const n of nodes) {
      n.x += n.vx;
      n.y += n.vy;
      n.z += n.vz;

      if (n.x > 760 || n.x < -760) n.vx *= -1;
      if (n.y > 520 || n.y < -520) n.vy *= -1;
      if (n.z > 820 || n.z < 120) n.vz *= -1;

      const offsetX = n.x + mouse.x * 40;
      const offsetY = n.y - mouse.y * 28;
      const scale = focalLength / n.z;
      const px = width / 2 + offsetX * scale;
      const py = height / 2 + offsetY * scale;

      projected.push({ px, py, scale, colorPrefix: n.colorPrefix });
    }

    for (let i = 0; i < projected.length; i++) {
      for (let j = i + 1; j < projected.length; j++) {
        const dx = projected[i].px - projected[j].px;
        const dy = projected[i].py - projected[j].py;
        const dist = Math.hypot(dx, dy);
        if (dist < 150) {
          const alpha = (1 - dist / 150) * 0.16;
          ctx.strokeStyle = `${projected[i].colorPrefix}${alpha.toFixed(3)})`;
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(projected[i].px, projected[i].py);
          ctx.lineTo(projected[j].px, projected[j].py);
          ctx.stroke();
        }
      }
    }

    for (const p of projected) {
      const r = Math.max(1.4, p.scale * 2.3);
      const alpha = Math.min(0.55, p.scale * 0.4);
      ctx.fillStyle = `${p.colorPrefix}${alpha.toFixed(3)})`;
      ctx.beginPath();
      ctx.arc(p.px, p.py, r, 0, Math.PI * 2);
      ctx.fill();
    }

    requestAnimationFrame(render);
  }

  render();
}

/* ==========================================================================
   2. Interactive 3D Perspective Card Tilt
   ========================================================================== */
function init3DTiltCards() {
  if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    return;
  }

  const tiltTargets = document.querySelectorAll(".card-hover, .hero-card, .kpi-card");
  tiltTargets.forEach((el) => {
    el.addEventListener("mousemove", (e) => {
      const rect = el.getBoundingClientRect();
      const x = (e.clientX - rect.left) / rect.width - 0.5;
      const y = (e.clientY - rect.top) / rect.height - 0.5;
      const rotateY = (x * 8).toFixed(2);
      const rotateX = (-y * 8).toFixed(2);
      el.style.transform = `perspective(950px) rotateX(${rotateX}deg) rotateY(${rotateY}deg) translateY(-4px)`;
    });

    el.addEventListener("mouseleave", () => {
      el.style.transform = "";
    });
  });
}

/* ==========================================================================
   3. Drag & Drop PDF Upload
   ========================================================================== */
function initDropzone() {
  const dropzone = document.getElementById("resumeDropzone");
  const fileInput = document.getElementById("resumeFileInput");
  const fileNameDisplay = document.getElementById("selectedFileName");
  const uploadForm = document.getElementById("resumeUploadForm");
  const submitBtn = document.getElementById("analyzeSubmitBtn");

  if (!dropzone || !fileInput) return;

  dropzone.addEventListener("click", () => fileInput.click());

  ["dragenter", "dragover"].forEach((evt) => {
    dropzone.addEventListener(evt, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropzone.classList.add("dragover");
    });
  });

  ["dragleave", "drop"].forEach((evt) => {
    dropzone.addEventListener(evt, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropzone.classList.remove("dragover");
    });
  });

  dropzone.addEventListener("drop", (e) => {
    const files = e.dataTransfer.files;
    if (files.length > 0) {
      fileInput.files = files;
      handleFilePreview(files[0]);
    }
  });

  fileInput.addEventListener("change", () => {
    if (fileInput.files.length > 0) {
      handleFilePreview(fileInput.files[0]);
    }
  });

  function handleFilePreview(file) {
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      alert("Please select a valid PDF (.pdf) file.");
      fileInput.value = "";
      if (fileNameDisplay) fileNameDisplay.textContent = "No file selected";
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      alert("File size exceeds 5 MB limit.");
      fileInput.value = "";
      if (fileNameDisplay) fileNameDisplay.textContent = "No file selected";
      return;
    }
    if (fileNameDisplay) {
      const sizeKb = Math.max(1, Math.round(file.size / 1024));
      fileNameDisplay.innerHTML = `<i class="bi bi-file-earmark-pdf-fill text-danger me-1"></i> <strong>${file.name}</strong> (${sizeKb} KB)`;
    }
  }

  if (uploadForm && submitBtn) {
    uploadForm.addEventListener("submit", () => {
      submitBtn.disabled = true;
      submitBtn.innerHTML =
        '<span class="spinner-border spinner-border-sm me-2"></span>Analyzing Resume with AI & NLP...';
    });
  }
}

/* ==========================================================================
   4. Chart.js Multi-Color Analytics Visualizations
   ========================================================================== */
function initCharts() {
  if (typeof Chart === "undefined") return;

  // 1. Skill Category Doughnut Chart (Vibrant Multi-Color Palette)
  const skillChartEl = document.getElementById("skillCategoryChart");
  if (skillChartEl && skillChartEl.dataset.labels) {
    const labels = JSON.parse(skillChartEl.dataset.labels);
    const values = JSON.parse(skillChartEl.dataset.values);
    if (labels.length > 0) {
      new Chart(skillChartEl, {
        type: "doughnut",
        data: {
          labels: labels,
          datasets: [
            {
              data: values,
              backgroundColor: [
                "#2563eb",
                "#06b6d4",
                "#8b5cf6",
                "#ec4899",
                "#10b981",
                "#f59e0b",
                "#ef4444",
              ],
              borderWidth: 2,
              borderColor: "#ffffff",
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { position: "bottom", labels: { boxWidth: 12, font: { size: 11 } } },
          },
        },
      });
    }
  }

  // 2. Score Breakdown Bar Chart
  const scoreChartEl = document.getElementById("scoreBreakdownChart");
  if (scoreChartEl && scoreChartEl.dataset.values) {
    const values = JSON.parse(scoreChartEl.dataset.values);
    new Chart(scoreChartEl, {
      type: "bar",
      data: {
        labels: ["Skills", "Experience", "Education", "Projects", "Certs", "Complete"],
        datasets: [
          {
            label: "Section Score (%)",
            data: values,
            backgroundColor: [
              "rgba(37, 99, 235, 0.88)",
              "rgba(6, 182, 212, 0.88)",
              "rgba(139, 92, 246, 0.88)",
              "rgba(16, 185, 129, 0.88)",
              "rgba(245, 158, 11, 0.88)",
              "rgba(236, 72, 153, 0.88)",
            ],
            borderRadius: 8,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { beginAtZero: true, max: 100, ticks: { callback: (v) => v + "%" } },
        },
        plugins: { legend: { display: false } },
      },
    });
  }

  // 3. AI Competency Radar Chart (6-Axis Multi-Color Graphic)
  const radarChartEl = document.getElementById("competencyRadarChart");
  if (radarChartEl && radarChartEl.dataset.values) {
    const values = JSON.parse(radarChartEl.dataset.values);
    new Chart(radarChartEl, {
      type: "radar",
      data: {
        labels: ["Skills", "Experience", "Education", "Projects", "Certifications", "Completeness"],
        datasets: [
          {
            label: "Candidate Profile (%)",
            data: values,
            backgroundColor: "rgba(139, 92, 246, 0.24)",
            borderColor: "#8b5cf6",
            borderWidth: 2.5,
            pointBackgroundColor: ["#2563eb", "#06b6d4", "#8b5cf6", "#10b981", "#f59e0b", "#ec4899"],
            pointBorderColor: "#ffffff",
            pointRadius: 4.5,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          r: {
            beginAtZero: true,
            max: 100,
            ticks: { stepSize: 25, display: false },
            grid: { color: "rgba(148, 163, 184, 0.25)" },
          },
        },
        plugins: { legend: { display: false } },
      },
    });
  }

  // 4. Top Job Match Comparison Horizontal Bar Chart
  const jobMatchChartEl = document.getElementById("jobMatchChart");
  if (jobMatchChartEl && jobMatchChartEl.dataset.labels) {
    const rawLabels = JSON.parse(jobMatchChartEl.dataset.labels);
    const labels = rawLabels.map((lbl) => (lbl.length > 24 ? lbl.slice(0, 22) + "..." : lbl));
    const values = JSON.parse(jobMatchChartEl.dataset.values);
    if (labels.length > 0) {
      new Chart(jobMatchChartEl, {
        type: "bar",
        data: {
          labels: labels,
          datasets: [
            {
              label: "Job Match (%)",
              data: values,
              backgroundColor: [
                "rgba(16, 185, 129, 0.88)",
                "rgba(37, 99, 235, 0.88)",
                "rgba(6, 182, 212, 0.88)",
                "rgba(139, 92, 246, 0.88)",
                "rgba(236, 72, 153, 0.88)",
              ],
              borderRadius: 6,
            },
          ],
        },
        options: {
          indexAxis: "y",
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            x: { beginAtZero: true, max: 100, ticks: { callback: (v) => v + "%" } },
            y: { ticks: { font: { size: 11 } } },
          },
          plugins: { legend: { display: false } },
        },
      });
    }
  }
}
