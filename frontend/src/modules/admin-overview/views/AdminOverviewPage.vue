<template>
  <section class="overview-page">
    <header class="hero">
      <div class="hero-left">
        <h1>管理视图</h1>
        <p>平台级问题态势总览，聚焦问题规模、分布与项目贡献。</p>
        <a-segmented v-model:value="viewMode" :options="viewOptions" size="large" class="view-switch" />
      </div>
      <a-tag color="geekblue">锚点日期：{{ currentDate }}</a-tag>
    </header>

    <div class="grid grid-top">
      <a-card class="fixed-card metric-total" title="问题总数">
        <div class="total-wrap">
          <p class="total-value">{{ metrics.totalIssues }}</p>
          <p class="total-range">{{ metrics.rangeStartDate }} ~ {{ metrics.rangeEndDate }}</p>
          <p class="total-meta">最近事件：{{ formatDateTime(metrics.lastEventAt) }}</p>
        </div>
      </a-card>

      <a-card class="fixed-card" title="严重性分布（饼图）">
        <div class="card-content">
          <div class="pie-wrap">
            <div class="pie" :style="severityPieStyle">
              <div class="pie-center">{{ metrics.totalIssues }}</div>
            </div>
          </div>
          <ul class="legend card-scroll">
            <li v-for="item in severityLegend" :key="`sev-${item.id}`" class="legend-row">
              <span class="legend-name"><i class="dot" :style="{ backgroundColor: item.color }" />{{ item.name }}</span>
              <span class="legend-value">{{ item.count }} ({{ item.percent }}%)</span>
            </li>
            <li v-if="severityLegend.length === 0" class="empty-text">暂无数据</li>
          </ul>
        </div>
      </a-card>

      <a-card class="fixed-card" title="AI 今日总结" :extra="summaryMetaText">
        <div class="summary card-scroll">
          <p v-if="!summary.summaryMarkdown.trim()" class="empty-text">今日暂无总结</p>
          <div v-else class="summary-markdown" v-html="summaryHtml"></div>
        </div>
      </a-card>
    </div>

    <div class="grid grid-bottom">
      <a-card class="fixed-card" title="类型分布（饼图）">
        <div class="card-content">
          <div class="pie-wrap">
            <div class="pie" :style="categoryPieStyle">
              <div class="pie-center">{{ metrics.totalIssues }}</div>
            </div>
          </div>
          <ul class="legend card-scroll">
            <li v-for="item in categoryLegend" :key="`cat-${item.id}`" class="legend-row">
              <span class="legend-name"><i class="dot" :style="{ backgroundColor: item.color }" />{{ item.name }}</span>
              <span class="legend-value">{{ item.count }} ({{ item.percent }}%)</span>
            </li>
            <li v-if="categoryLegend.length === 0" class="empty-text">暂无数据</li>
          </ul>
        </div>
      </a-card>

      <a-card class="fixed-card" title="项目分布 Top10（按问题数）">
        <ul class="hbars card-scroll">
          <li v-for="item in metrics.byProject" :key="`issue-top-${item.projectId ?? item.projectName}`" class="hbar-row">
            <div class="hbar-head">
              <span class="hbar-name">{{ item.projectName }}</span>
              <strong class="hbar-count">{{ item.count }}</strong>
            </div>
            <div class="hbar-track">
              <div class="hbar-fill issue-fill" :style="{ width: `${toPercent(item.count, issueProjectMax)}%` }"></div>
            </div>
          </li>
          <li v-if="metrics.byProject.length === 0" class="empty-text">暂无数据</li>
        </ul>
      </a-card>

      <a-card class="fixed-card" title="项目 PR 数量 Top10">
        <ul class="hbars card-scroll">
          <li
            v-for="item in metrics.byProjectPrCount"
            :key="`pr-top-${item.projectId ?? item.projectName}`"
            class="hbar-row"
          >
            <div class="hbar-head">
              <span class="hbar-name">{{ item.projectName }}</span>
              <strong class="hbar-count">{{ item.count }}</strong>
            </div>
            <div class="hbar-track">
              <div class="hbar-fill pr-fill" :style="{ width: `${toPercent(item.count, prProjectMax)}%` }"></div>
            </div>
          </li>
          <li v-if="metrics.byProjectPrCount.length === 0" class="empty-text">暂无数据</li>
        </ul>
      </a-card>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, shallowRef, watch } from "vue";
import { message } from "ant-design-vue";

import { adminOverviewApi, type DailySummary, type OverviewMetricBucket, type OverviewMetrics } from "../api/adminOverviewApi";

const SHANGHAI_TIME_ZONE = "Asia/Shanghai";

const viewOptions = [
  { label: "日视图", value: "day" },
  { label: "周视图", value: "week" },
  { label: "月视图", value: "month" }
];

const viewMode = shallowRef<"day" | "week" | "month">("day");

const metrics = reactive<OverviewMetrics>({
  view: "day",
  date: "",
  rangeStartDate: "",
  rangeEndDate: "",
  totalIssues: 0,
  totalIssuesToday: 0,
  bySeverity: [],
  byCategory: [],
  byProject: [],
  byProjectPrCount: [],
  lastEventAt: null
});

const summary = reactive<DailySummary>({
  date: "",
  summaryMarkdown: "",
  sourceIssueCount: 0,
  lastGeneratedAt: null,
  status: "skipped"
});

const currentDate = shallowRef("");

const shanghaiToday = (): string =>
  new Intl.DateTimeFormat("sv-SE", {
    timeZone: SHANGHAI_TIME_ZONE,
    year: "numeric",
    month: "2-digit",
    day: "2-digit"
  }).format(new Date());

const formatDateTime = (value: string | null): string => {
  if (!value) {
    return "--";
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return "--";
  }
  return new Intl.DateTimeFormat("zh-CN", {
    timeZone: SHANGHAI_TIME_ZONE,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit"
  }).format(parsed);
};

const summaryMetaText = computed(() => `生成时间：${formatDateTime(summary.lastGeneratedAt)}`);

const escapeHtml = (value: string): string =>
  value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll("\"", "&quot;")
    .replaceAll("'", "&#39;");

const renderInlineMarkdown = (value: string): string => {
  let html = escapeHtml(value);
  html = html.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  html = html.replace(/`([^`]+)`/g, "<code>$1</code>");
  return html;
};

const renderMarkdown = (raw: string): string => {
  const lines = raw.replace(/\r\n/g, "\n").split("\n");
  const html: string[] = [];
  let inList = false;
  let inCode = false;

  const closeListIfNeeded = () => {
    if (inList) {
      html.push("</ul>");
      inList = false;
    }
  };

  for (const line of lines) {
    if (line.startsWith("```")) {
      closeListIfNeeded();
      if (!inCode) {
        html.push("<pre><code>");
        inCode = true;
      } else {
        html.push("</code></pre>");
        inCode = false;
      }
      continue;
    }

    if (inCode) {
      html.push(`${escapeHtml(line)}\n`);
      continue;
    }

    if (/^\s*[-*]\s+/.test(line)) {
      if (!inList) {
        html.push("<ul>");
        inList = true;
      }
      html.push(`<li>${renderInlineMarkdown(line.replace(/^\s*[-*]\s+/, ""))}</li>`);
      continue;
    }

    closeListIfNeeded();

    if (!line.trim()) {
      continue;
    }

    if (line.startsWith("### ")) {
      html.push(`<h3>${renderInlineMarkdown(line.slice(4))}</h3>`);
      continue;
    }
    if (line.startsWith("## ")) {
      html.push(`<h2>${renderInlineMarkdown(line.slice(3))}</h2>`);
      continue;
    }
    if (line.startsWith("# ")) {
      html.push(`<h1>${renderInlineMarkdown(line.slice(2))}</h1>`);
      continue;
    }

    html.push(`<p>${renderInlineMarkdown(line)}</p>`);
  }

  closeListIfNeeded();
  if (inCode) {
    html.push("</code></pre>");
  }
  return html.join("");
};

const summaryHtml = computed(() => renderMarkdown(summary.summaryMarkdown || ""));

const toPercent = (value: number, total: number): number => {
  if (total <= 0) {
    return 0;
  }
  return Math.max(6, Math.round((value / total) * 100));
};

const decorateLegend = (items: OverviewMetricBucket[]) => {
  const total = items.reduce((acc, item) => acc + item.count, 0);
  return items.map((item) => ({
    ...item,
    percent: total > 0 ? Math.round((item.count / total) * 100) : 0
  }));
};

const buildPieStyle = (items: OverviewMetricBucket[]) => {
  if (items.length === 0) {
    return { background: "conic-gradient(#E6EDF7 0deg 360deg)" };
  }
  const total = items.reduce((sum, row) => sum + row.count, 0);
  let start = 0;
  const slices = items.map((row) => {
    const ratio = total > 0 ? row.count / total : 0;
    const end = start + ratio * 360;
    const seg = `${row.color} ${start}deg ${end}deg`;
    start = end;
    return seg;
  });
  return { background: `conic-gradient(${slices.join(",")})` };
};

const severityLegend = computed(() => decorateLegend(metrics.bySeverity));
const categoryLegend = computed(() => decorateLegend(metrics.byCategory));
const severityPieStyle = computed(() => buildPieStyle(metrics.bySeverity));
const categoryPieStyle = computed(() => buildPieStyle(metrics.byCategory));

const issueProjectMax = computed(() => Math.max(1, ...metrics.byProject.map((item) => item.count)));
const prProjectMax = computed(() => Math.max(1, ...metrics.byProjectPrCount.map((item) => item.count)));

const loadMetrics = async () => {
  const data = await adminOverviewApi.getOverviewMetrics(currentDate.value, viewMode.value);
  metrics.view = data.view;
  metrics.date = data.date;
  metrics.rangeStartDate = data.rangeStartDate;
  metrics.rangeEndDate = data.rangeEndDate;
  metrics.totalIssues = data.totalIssues;
  metrics.totalIssuesToday = data.totalIssuesToday;
  metrics.bySeverity = data.bySeverity;
  metrics.byCategory = data.byCategory;
  metrics.byProject = data.byProject;
  metrics.byProjectPrCount = data.byProjectPrCount;
  metrics.lastEventAt = data.lastEventAt;
};

const loadSummary = async () => {
  const data = await adminOverviewApi.getDailySummary(shanghaiToday());
  summary.date = data.date;
  summary.summaryMarkdown = data.summaryMarkdown;
  summary.sourceIssueCount = data.sourceIssueCount;
  summary.lastGeneratedAt = data.lastGeneratedAt;
  summary.status = data.status;
};

const loadAll = async () => {
  await Promise.all([loadMetrics(), loadSummary()]);
};

let metricsTimer: ReturnType<typeof setInterval> | null = null;
let summaryTimer: ReturnType<typeof setInterval> | null = null;

const startAutoRefresh = () => {
  if (metricsTimer) {
    clearInterval(metricsTimer);
  }
  if (summaryTimer) {
    clearInterval(summaryTimer);
  }

  metricsTimer = setInterval(() => {
    void loadMetrics();
  }, 30_000);

  summaryTimer = setInterval(() => {
    void loadSummary();
  }, 60_000);
};

const stopAutoRefresh = () => {
  if (metricsTimer) {
    clearInterval(metricsTimer);
    metricsTimer = null;
  }
  if (summaryTimer) {
    clearInterval(summaryTimer);
    summaryTimer = null;
  }
};

watch(viewMode, async () => {
  try {
    await loadMetrics();
  } catch (error) {
    const err = error as Error;
    message.error(err.message || "统计数据刷新失败");
  }
});

onMounted(async () => {
  currentDate.value = shanghaiToday();
  try {
    await loadAll();
    startAutoRefresh();
  } catch (error) {
    const err = error as Error;
    message.error(err.message || "管理视图加载失败");
  }
});

onUnmounted(() => {
  stopAutoRefresh();
});
</script>

<style scoped>
.overview-page {
  display: grid;
  gap: 16px;
  padding: 8px;
}

.hero {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  border-radius: 16px;
  padding: 18px;
  background: linear-gradient(125deg, rgba(255, 236, 214, 0.86), rgba(224, 243, 255, 0.9));
}

.hero-left {
  display: grid;
  gap: 10px;
  justify-items: start;
}

.hero h1 {
  margin: 0;
}

.hero p {
  margin: 0;
  color: #566682;
}

.grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.fixed-card {
  border-radius: 14px;
  height: 340px;
}

:deep(.fixed-card .ant-card-body) {
  height: calc(100% - 57px);
  display: flex;
  flex-direction: column;
}

.metric-total .total-wrap {
  height: 100%;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 8px;
}

.total-value {
  margin: 0;
  font-size: 58px;
  font-weight: 700;
  line-height: 1;
  color: #1f3d62;
}

.total-range {
  margin: 0;
  color: #4d6487;
  font-weight: 600;
}

.total-meta {
  margin: 0;
  color: #7989a2;
}

.card-content {
  display: grid;
  grid-template-columns: 130px 1fr;
  gap: 12px;
  height: 100%;
}

.pie-wrap {
  display: flex;
  align-items: center;
  justify-content: center;
}

.pie {
  width: 116px;
  height: 116px;
  border-radius: 50%;
  position: relative;
}

.pie::after {
  content: "";
  position: absolute;
  inset: 22px;
  border-radius: 50%;
  background: #ffffff;
}

.pie-center {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 22px;
  font-weight: 700;
  color: #1f3e64;
  z-index: 1;
}

.legend {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 8px;
  align-content: center;
}

.legend-row {
  display: inline-flex;
  justify-content: flex-start;
  align-items: center;
  gap: 8px;
  width: fit-content;
  max-width: 100%;
  padding: 4px 8px;
  border-radius: 999px;
  background: #f5f8fd;
}

.legend-name {
  color: #284767;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  flex-shrink: 0;
}

.legend-value {
  color: #2b4667;
  font-weight: 700;
  flex-shrink: 0;
  font-size: 12px;
  padding: 1px 6px;
  border-radius: 999px;
  background: #e9f1fb;
}

.summary {
  height: 100%;
}

.view-switch {
  width: fit-content;
  max-width: 100%;
}

.hbars {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 10px;
}

.hbar-row {
  display: grid;
  gap: 6px;
}

.hbar-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.hbar-name {
  color: #2a4666;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.hbar-count {
  color: #243f60;
}

.hbar-track {
  height: 10px;
  background: #eaf1fa;
  border-radius: 999px;
  overflow: hidden;
}

.hbar-fill {
  height: 100%;
  border-radius: inherit;
}

.issue-fill {
  background: linear-gradient(90deg, #ff9a76, #5fa8ff);
}

.pr-fill {
  background: linear-gradient(90deg, #4bc7a1, #52a7ff);
}

.empty-text {
  color: #8b98ac;
}

.card-scroll {
  overflow-y: auto;
  padding-right: 4px;
}

.card-scroll::-webkit-scrollbar {
  width: 8px;
}

.card-scroll::-webkit-scrollbar-thumb {
  background: linear-gradient(180deg, #b7cbf7, #9fd3f6);
  border-radius: 8px;
}

.card-scroll::-webkit-scrollbar-track {
  background: rgba(227, 236, 250, 0.55);
  border-radius: 8px;
}

.summary-markdown {
  color: #213c5c;
  line-height: 1.6;
}

.summary-markdown :deep(h1),
.summary-markdown :deep(h2),
.summary-markdown :deep(h3) {
  margin: 0 0 8px;
  color: #1f3e63;
}

.summary-markdown :deep(p) {
  margin: 0 0 8px;
}

.summary-markdown :deep(ul) {
  margin: 0 0 8px 18px;
  padding: 0;
}

.summary-markdown :deep(li) {
  margin-bottom: 4px;
}

.summary-markdown :deep(code) {
  padding: 1px 5px;
  border-radius: 4px;
  background: #eef3fb;
  font-family: "Consolas", "Courier New", monospace;
}

.summary-markdown :deep(pre) {
  margin: 0 0 8px;
  padding: 10px;
  border-radius: 8px;
  background: #f5f8fc;
  overflow-x: auto;
}

@media (max-width: 1200px) {
  .grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 760px) {
  .grid {
    grid-template-columns: 1fr;
  }

  .hero {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
