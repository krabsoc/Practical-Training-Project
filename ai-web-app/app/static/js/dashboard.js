document.addEventListener("DOMContentLoaded", () => {
  const sidebar = document.getElementById("sidebar");
  const sidebarToggle = document.getElementById("sidebarToggle");
  const totalDataCount = document.getElementById("totalDataCount");
  const totalDataDelta = document.getElementById("totalDataDelta");
  const totalDataProgress = document.getElementById("totalDataProgress");
  const totalCrawlerCount = document.getElementById("totalCrawlerCount");
  const activeCrawlerCount = document.getElementById("activeCrawlerCount");
  const crawlerProgress = document.getElementById("crawlerProgress");
  const engineState = document.getElementById("engineState");
  const engineLoadText = document.getElementById("engineLoadText");
  const engineProgress = document.getElementById("engineProgress");
  const uptimeHours = document.getElementById("uptimeHours");
  const currentTime = document.getElementById("currentTime");
  const cpuUsage = document.getElementById("cpuUsage");
  const memoryUsage = document.getElementById("memoryUsage");
  const cpuUsageBar = document.getElementById("cpuUsageBar");
  const memoryUsageBar = document.getElementById("memoryUsageBar");

  if (sidebarToggle) {
    sidebarToggle.addEventListener("click", () => {
      sidebar.classList.toggle("open");
    });
  }

  const formatNumber = (value) => {
    if (typeof value !== "number") {
      return "--";
    }
    return value.toLocaleString("zh-CN");
  };

  const updateSystemUsage = async () => {
    try {
      const resp = await fetch("/dashboard/system");
      const data = await resp.json();
      if (!resp.ok) {
        return;
      }
      if (uptimeHours) {
        uptimeHours.textContent = data.uptime_hours ?? "--";
      }
      if (currentTime) {
        currentTime.textContent = data.now || "--:--:--";
      }
      if (cpuUsage && cpuUsageBar) {
        const cpu = data.cpu_percent ?? 0;
        cpuUsage.textContent = `${cpu}%`;
        cpuUsageBar.style.width = `${cpu}%`;
      }
      if (memoryUsage && memoryUsageBar) {
        const mem = data.memory_percent ?? 0;
        memoryUsage.textContent = `${mem}%`;
        memoryUsageBar.style.width = `${mem}%`;
      }
    } catch (err) {
      // ignore
    }
  };

  updateSystemUsage();
  setInterval(updateSystemUsage, 5000);

  const trendChartEl = document.getElementById("trendChart");
  const sourceChartEl = document.getElementById("sourceChart");
  let trendChart = null;
  let sourceChart = null;

  const initCharts = () => {
    if (typeof echarts === "undefined" || !trendChartEl || !sourceChartEl) {
      return;
    }
    trendChart = echarts.init(trendChartEl, "dark");
    sourceChart = echarts.init(sourceChartEl, "dark");
    window.addEventListener("resize", () => {
      trendChart.resize();
      sourceChart.resize();
    });
  };

  const updateCharts = (trend, sources) => {
    if (!trendChart || !sourceChart) {
      return;
    }
    const labels = trend.map((item) => item.day?.slice(5) || item.day);
    const counts = trend.map((item) => item.total || 0);
    trendChart.setOption({
      color: ["#2f6bff", "#18d3c0"],
      tooltip: { trigger: "axis" },
      legend: { data: ["采集数据量", "处理数据量"], textStyle: { color: "#8b97b8" } },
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
          name: "采集数据量",
          type: "line",
          smooth: true,
          data: counts,
          lineStyle: { width: 3, color: "#5ad3ff" },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: "rgba(90, 211, 255, 0.35)" },
              { offset: 1, color: "rgba(47, 107, 255, 0.05)" },
            ]),
          },
          symbol: "circle",
          symbolSize: 7,
          itemStyle: { color: "#5ad3ff" },
        },
        {
          name: "7日均值",
          type: "line",
          smooth: true,
          data: counts.map((_, idx) => {
            const slice = counts.slice(Math.max(0, idx - 2), idx + 1);
            const sum = slice.reduce((acc, val) => acc + val, 0);
            return Math.round(sum / slice.length);
          }),
          lineStyle: { width: 2, color: "rgba(88, 126, 255, 0.6)", type: "dashed" },
          symbol: "none",
        },
      ],
    });

    const sourceData = sources.map((item) => ({
      value: item.total,
      name: item.source_code,
    }));
    sourceChart.setOption({
      tooltip: { trigger: "item" },
      legend: {
        orient: "vertical",
        left: "left",
        textStyle: { color: "#8b97b8" },
      },
      series: [
        {
          name: "数据来源",
          type: "pie",
          radius: ["40%", "70%"],
          itemStyle: {
            borderRadius: 8,
            borderColor: "#0f172a",
            borderWidth: 2,
          },
          label: { show: false },
          emphasis: {
            label: {
              show: true,
              fontSize: 14,
              fontWeight: "bold",
              color: "#fff",
            },
          },
          labelLine: { show: false },
          data: sourceData,
        },
      ],
    });
  };

  const updateStats = async () => {
    try {
      const resp = await fetch("/dashboard/stats");
      const data = await resp.json();
      if (!resp.ok) {
        return;
      }
      if (totalDataCount) {
        totalDataCount.textContent = formatNumber(data.total_data);
      }
      if (totalDataDelta) {
        const delta = Array.isArray(data.trend)
          ? data.trend.reduce((sum, item) => sum + (item.total || 0), 0)
          : 0;
        totalDataDelta.textContent = formatNumber(delta);
      }
      if (totalDataProgress) {
        const totals = Array.isArray(data.trend)
          ? data.trend.map((item) => item.total || 0)
          : [];
        const last = totals.length ? totals[totals.length - 1] : 0;
        const max = totals.length ? Math.max(...totals) : 0;
        const percent = max ? Math.round((last / max) * 100) : 0;
        totalDataProgress.style.width = `${percent}%`;
      }
      if (totalCrawlerCount) {
        totalCrawlerCount.textContent = formatNumber(data.total_crawlers);
      }
      if (activeCrawlerCount) {
        activeCrawlerCount.textContent = formatNumber(data.active_crawlers);
      }
      if (crawlerProgress) {
        const percent = data.total_crawlers
          ? Math.round((data.active_crawlers / data.total_crawlers) * 100)
          : 0;
        crawlerProgress.style.width = `${percent}%`;
      }
      if (engineState) {
        engineState.textContent = data.engine_state || "--";
      }
      if (engineLoadText) {
        const load = data.engine_load ?? 0;
        engineLoadText.textContent = `负载 ${load}%`;
      }
      if (engineProgress) {
        const load = data.engine_load ?? 0;
        engineProgress.style.width = `${load}%`;
      }
      updateCharts(data.trend || [], data.sources || []);
    } catch (err) {
      // ignore
    }
  };

  initCharts();
  updateStats();
});
