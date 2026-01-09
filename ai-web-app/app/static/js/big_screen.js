document.addEventListener("DOMContentLoaded", () => {
  const timeEl = document.getElementById("screenTime");
  const aiState = document.getElementById("aiState");
  const todayCollect = document.getElementById("todayCollect");
  const weekCollect = document.getElementById("weekCollect");
  const monthCollect = document.getElementById("monthCollect");
  const deepCollecting = document.getElementById("deepCollecting");
  const totalCollect = document.getElementById("totalCollect");
  const aiDepth = document.getElementById("aiDepth");
  const chatSessions = document.getElementById("chatSessions");
  const queueList = document.getElementById("queueList");

  const setTime = () => {
    const now = new Date();
    const parts = [
      now.getFullYear(),
      String(now.getMonth() + 1).padStart(2, "0"),
      String(now.getDate()).padStart(2, "0"),
    ];
    const timeParts = [now.getHours(), now.getMinutes(), now.getSeconds()].map((n) =>
      String(n).padStart(2, "0")
    );
    if (timeEl) {
      timeEl.textContent = `${parts.join("/") } ${timeParts.join(":")}`;
    }
  };

  setTime();
  setInterval(setTime, 1000);

  const charts = {};
  const initChart = (id) => {
    const el = document.getElementById(id);
    if (!el || typeof echarts === "undefined") {
      return null;
    }
    return echarts.init(el, "dark");
  };

  charts.source = initChart("sourcePie");
  charts.trend = initChart("trendLine");
  charts.hot = initChart("hotWords");
  charts.radar = initChart("radarChart");

  const initThreeGlobe = async () => {
    const container = document.getElementById("globe");
    const canvas = document.getElementById("globeCanvas");
    if (!container || !canvas || typeof THREE === "undefined") {
      return;
    }

    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    renderer.setPixelRatio(window.devicePixelRatio || 1);
    renderer.setSize(container.clientWidth, container.clientHeight, false);
    renderer.outputEncoding = THREE.sRGBEncoding;
    renderer.setClearColor(0x000000, 0);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(
      35,
      container.clientWidth / container.clientHeight,
      0.1,
      100
    );
    camera.position.set(0, 0, 4.6);

    const controls = new THREE.OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.rotateSpeed = 0.4;
    controls.enablePan = false;
    controls.minDistance = 3;
    controls.maxDistance = 6;
    controls.autoRotate = true;
    controls.autoRotateSpeed = 0.25;

    const ambient = new THREE.AmbientLight(0x6da7ff, 0.35);
    scene.add(ambient);
    const sunLight = new THREE.DirectionalLight(0xffffff, 1.15);
    sunLight.position.set(5, 2, 3);
    scene.add(sunLight);

    const loadTexture = (url) =>
      new Promise((resolve) => {
        const loader = new THREE.TextureLoader();
        loader.load(
          url,
          (tex) => {
            tex.encoding = THREE.sRGBEncoding;
            tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
            resolve(tex);
          },
          undefined,
          () => resolve(null)
        );
      });

    const [dayMap, specularMap, cloudMap] = await Promise.all([
      loadTexture("/static/img/earth_day_real.jpg"),
      loadTexture("/static/img/earth_specular.jpg"),
      loadTexture("/static/img/earth_clouds.png"),
    ]);

    if (!dayMap) {
      console.error("Earth texture failed to load.");
      return;
    }

    const earthMaterial = new THREE.MeshPhongMaterial({
      map: dayMap,
      specularMap: specularMap || null,
      specular: new THREE.Color(0x243b4f),
      shininess: 12,
    });
    const earth = new THREE.Mesh(new THREE.SphereGeometry(1.6, 96, 96), earthMaterial);
    earth.rotation.y = Math.PI;
    scene.add(earth);

    if (cloudMap) {
      const cloudMaterial = new THREE.MeshLambertMaterial({
        map: cloudMap,
        transparent: true,
        opacity: 0.65,
        depthWrite: false,
      });
      const cloudMesh = new THREE.Mesh(
        new THREE.SphereGeometry(1.62, 96, 96),
        cloudMaterial
      );
      scene.add(cloudMesh);
      earth.userData.cloudMesh = cloudMesh;
    }

    const glowMaterial = new THREE.ShaderMaterial({
      uniforms: {
        glowColor: { value: new THREE.Color("#6ad5ff") },
        c: { value: 0.35 },
        p: { value: 3.0 },
      },
      vertexShader: `
        varying vec3 vNormal;
        void main() {
          vNormal = normalize(normalMatrix * normal);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform vec3 glowColor;
        uniform float c;
        uniform float p;
        varying vec3 vNormal;
        void main() {
          float intensity = pow(c - dot(vNormal, vec3(0.0, 0.0, 1.0)), p);
          gl_FragColor = vec4(glowColor, intensity);
        }
      `,
      transparent: true,
      blending: THREE.AdditiveBlending,
      side: THREE.BackSide,
    });
    const glowMesh = new THREE.Mesh(
      new THREE.SphereGeometry(1.66, 96, 96),
      glowMaterial
    );
    scene.add(glowMesh);

    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();
    const onPick = (event) => {
      const rect = renderer.domElement.getBoundingClientRect();
      pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
      raycaster.setFromCamera(pointer, camera);
      const hits = raycaster.intersectObject(earth, false);
      if (!hits.length) {
        return;
      }
      const local = earth.worldToLocal(hits[0].point.clone()).normalize();
      const lat = 90 - THREE.MathUtils.radToDeg(Math.acos(local.y));
      let lng = THREE.MathUtils.radToDeg(Math.atan2(local.z, local.x)) - 180;
      if (lng < -180) lng += 360;
      if (lng > 180) lng -= 360;
      const payload = {
        lat: Number(lat.toFixed(4)),
        lng: Number(lng.toFixed(4)),
      };
      if (typeof window.onGlobePick === "function") {
        window.onGlobePick(payload);
      }
      window.dispatchEvent(new CustomEvent("globe:pick", { detail: payload }));
    };
    renderer.domElement.addEventListener("click", onPick);

    const onResize = () => {
      const width = container.clientWidth;
      const height = container.clientHeight;
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
    };
    window.addEventListener("resize", onResize);

    const animate = () => {
      controls.update();
      if (earth.userData.cloudMesh) {
        earth.userData.cloudMesh.rotation.y += 0.0004;
      }
      renderer.render(scene, camera);
      requestAnimationFrame(animate);
    };
    requestAnimationFrame(animate);
  };

  const renderQueue = (deepSummary, chatSummary) => {
    if (!queueList) {
      return;
    }
    queueList.innerHTML = "";
    const rows = [
      { name: "深采任务", value: deepSummary.success, total: deepSummary.total || 1 },
      { name: "AI会话", value: chatSummary.sessions, total: Math.max(chatSummary.sessions, 10) },
      { name: "消息累计", value: chatSummary.messages, total: Math.max(chatSummary.messages, 10) },
    ];
    rows.forEach((row) => {
      const item = document.createElement("div");
      item.className = "queue-item";
      const label = document.createElement("span");
      label.textContent = row.name;
      const bar = document.createElement("div");
      bar.className = "queue-bar";
      const fill = document.createElement("span");
      const percent = Math.min(100, Math.round((row.value / row.total) * 100));
      fill.style.width = `${percent}%`;
      bar.appendChild(fill);
      const value = document.createElement("span");
      value.textContent = `${row.value}`;
      item.appendChild(label);
      item.appendChild(bar);
      item.appendChild(value);
      queueList.appendChild(item);
    });
  };

  const loadData = async () => {
    const resp = await fetch("/big-screen/data");
    const data = await resp.json();
    if (!resp.ok) {
      return;
    }
    if (aiState) {
      aiState.textContent = data.ai_state || "--";
    }
    if (todayCollect) {
      todayCollect.textContent = data.collect.today ?? 0;
    }
    if (weekCollect) {
      weekCollect.textContent = data.collect.week ?? 0;
    }
    if (monthCollect) {
      monthCollect.textContent = data.collect.month ?? 0;
    }
    if (deepCollecting) {
      deepCollecting.textContent = data.deep_summary.success ?? 0;
    }
    if (totalCollect) {
      totalCollect.textContent = data.collect.total ?? 0;
    }
    if (aiDepth) {
      aiDepth.textContent = data.ai_depth ?? 0;
    }
    if (chatSessions) {
      chatSessions.textContent = data.chat_summary.sessions ?? 0;
    }

    if (charts.source) {
      charts.source.setOption({
        tooltip: { trigger: "item" },
        series: [
          {
            name: "来源分布",
            type: "pie",
            radius: ["45%", "70%"],
            label: { color: "#cbd6f2" },
            data: data.sources.map((item) => ({
              value: item.total,
              name: item.source_code,
            })),
            itemStyle: { borderColor: "#0a1220", borderWidth: 2 },
          },
        ],
      });
    }

    if (charts.trend) {
      const labels = data.trend.map((item) => item.day?.slice(5) || item.day);
      const counts = data.trend.map((item) => item.total || 0);
      charts.trend.setOption({
        grid: { left: "3%", right: "4%", bottom: "3%", containLabel: true },
        xAxis: {
          type: "category",
          data: labels,
          axisLine: { lineStyle: { color: "#2d3751" } },
          axisLabel: { color: "#8b97b8" },
        },
        yAxis: {
          type: "value",
          axisLine: { lineStyle: { color: "#2d3751" } },
          axisLabel: { color: "#8b97b8" },
          splitLine: { lineStyle: { color: "#1f2a40" } },
        },
        series: [
          {
            type: "line",
            smooth: true,
            data: counts,
            areaStyle: { color: "rgba(47, 107, 255, 0.25)" },
            lineStyle: { color: "#53d0ff", width: 3 },
            symbolSize: 8,
          },
        ],
      });
    }

    if (charts.hot) {
      charts.hot.setOption({
        grid: { left: "3%", right: "3%", bottom: "3%", containLabel: true },
        xAxis: { type: "value", axisLabel: { color: "#8b97b8" } },
        yAxis: {
          type: "category",
          data: data.queries.map((item) => item.name),
          axisLabel: { color: "#8b97b8" },
        },
        series: [
          {
            type: "bar",
            data: data.queries.map((item) => item.total),
            barWidth: "60%",
            itemStyle: {
              color: new echarts.graphic.LinearGradient(1, 0, 0, 0, [
                { offset: 0, color: "#48e5ff" },
                { offset: 1, color: "#2f6bff" },
              ]),
            },
          },
        ],
      });
    }

    if (charts.radar) {
      charts.radar.setOption({
        radar: {
          indicator: data.radar.map((item) => ({ name: item.name, max: 20 })),
          axisName: { color: "#b8c8f5" },
          splitLine: { lineStyle: { color: "rgba(88,126,255,0.25)" } },
          splitArea: { areaStyle: { color: ["rgba(7,15,30,0.5)", "rgba(7,15,30,0.8)"] } },
          axisLine: { lineStyle: { color: "rgba(88,126,255,0.4)" } },
        },
        series: [
          {
            type: "radar",
            data: [
              {
                value: data.radar.map((item) => item.value),
                areaStyle: { color: "rgba(47,107,255,0.3)" },
                lineStyle: { color: "#5ad3ff" },
              },
            ],
          },
        ],
      });
    }

    renderQueue(data.deep_summary, data.chat_summary);
  };

  loadData();
  setInterval(loadData, 15000);
  initThreeGlobe();
});
