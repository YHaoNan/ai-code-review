<template>
  <section class="project-page">
    <header class="hero">
      <div>
        <h1>项目管理</h1>
        <p>维护项目元数据、规则绑定、标签和项目私有 Prompt 配置。</p>
      </div>
      <a-button type="primary" @click="openCreate">新增项目</a-button>
    </header>

    <ProjectQueryBar
      v-model:name="filters.name"
      v-model:tagIds="filters.tagIds"
      :tag-options="tagOptions"
      @search="onSearch"
      @reset="onReset"
    />

    <ProjectListTable
      :items="listState.items"
      :loading="listState.loading"
      :page="listState.page"
      :page-size="listState.pageSize"
      :total="listState.total"
      @detail="openDetail"
      @open-pr="openPrDrawer"
      @open-issue="openIssueDrawer"
      @edit="openEdit"
      @delete="onDelete"
      @page-change="onPageChange"
    />

    <ProjectDetailDrawer
      :open="detailState.open"
      :loading="detailState.loading"
      :detail="detailState.detail"
      @close="closeDetail"
      @edit="openEditFromDetail"
    />

    <ProjectPrDrawer
      :open="prDrawerState.open"
      :loading="prDrawerState.loading"
      :items="prDrawerState.items"
      :total="prDrawerState.total"
      :page="prDrawerState.page"
      :page-size="prDrawerState.pageSize"
      :filters="prDrawerState.filters"
      @close="closePrDrawer"
      @page-change="loadPrDrawer"
      @filters-change="onPrFiltersChange"
      @search="onPrSearch"
      @reset="onPrReset"
      @open-issues="openIssueDrawerByPr"
    />

    <ProjectIssueDrawer
      :open="issueDrawerState.open"
      :loading="issueDrawerState.loading"
      :items="issueDrawerState.items"
      :total="issueDrawerState.total"
      :page="issueDrawerState.page"
      :page-size="issueDrawerState.pageSize"
      :filters="issueDrawerState.filters"
      :prs="issueDrawerState.prOptions"
      :categories="newFormInit.issueCategories"
      :severities="newFormInit.severityLevels"
      @close="closeIssueDrawer"
      @page-change="loadIssueDrawer"
      @filters-change="onIssueFiltersChange"
      @search="onIssueSearch"
      @reset="onIssueReset"
    />

    <ProjectFormDrawer
      :open="formState.open"
      :title="formState.mode === 'create' ? '新建项目' : '编辑项目'"
      :model-value="formState.model"
      :rules="rules"
      :saving="formState.saving"
      @cancel="closeForm"
      @save="onSave"
    />
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive } from "vue";
import { message } from "ant-design-vue";

import {
  projectManagementApi,
  type NewFormInit,
  type ProjectDetail,
  type ProjectFormPayload,
  type ProjectIssueItem,
  type ProjectListItem,
  type ProjectPrItem,
  type RuleItem
} from "../api/projectManagementApi";
import ProjectDetailDrawer from "../components/ProjectDetailDrawer.vue";
import ProjectFormDrawer from "../components/ProjectFormDrawer.vue";
import ProjectIssueDrawer from "../components/ProjectIssueDrawer.vue";
import ProjectListTable from "../components/ProjectListTable.vue";
import ProjectPrDrawer from "../components/ProjectPrDrawer.vue";
import ProjectQueryBar from "../components/ProjectQueryBar.vue";

interface EditablePromptIssue {
  issueCategoryId: number;
  name: string;
  color: string;
  prompt: string;
}

interface EditablePromptSeverity {
  severityLevelId: number;
  name: string;
  color: string;
  prompt: string;
}

interface EditableProjectModel {
  id?: number;
  name: string;
  description: string;
  repoUrl: string;
  targetBranches: string[];
  fileExcludePatterns: string[];
  tagNames: string[];
  ruleIds: number[];
  issueCategoryPrompts: EditablePromptIssue[];
  severityLevelPrompts: EditablePromptSeverity[];
}

const rules = reactive<RuleItem[]>([]);
const filters = reactive({
  name: "",
  tagIds: [] as number[]
});

const newFormInit = reactive<NewFormInit>({
  issueCategories: [],
  severityLevels: []
});

const listState = reactive({
  loading: false,
  page: 1,
  pageSize: 20,
  total: 0,
  items: [] as ProjectListItem[]
});

const detailState = reactive({
  open: false,
  loading: false,
  detail: null as ProjectDetail | null
});

const formState = reactive({
  open: false,
  mode: "create" as "create" | "edit",
  saving: false,
  model: {
    name: "",
    description: "",
    repoUrl: "",
    targetBranches: [],
    fileExcludePatterns: [],
    tagNames: [],
    ruleIds: [],
    issueCategoryPrompts: [],
    severityLevelPrompts: []
  } as EditableProjectModel
});

const prDrawerState = reactive({
  open: false,
  loading: false,
  projectId: 0,
  page: 1,
  pageSize: 20,
  total: 0,
  items: [] as ProjectPrItem[],
  filters: { status: "", keyword: "" }
});

const issueDrawerState = reactive({
  open: false,
  loading: false,
  projectId: 0,
  page: 1,
  pageSize: 20,
  total: 0,
  items: [] as ProjectIssueItem[],
  filters: { prId: undefined as number | undefined, categoryId: undefined as number | undefined, severityId: undefined as number | undefined },
  prOptions: [] as ProjectPrItem[]
});

const tagOptions = computed(() => {
  const map = new Map<number, string>();
  listState.items.forEach((project) => {
    project.tags.forEach((tag) => map.set(tag.id, tag.name));
  });
  return Array.from(map.entries()).map(([value, label]) => ({ value, label }));
});

const toEditableModelFromInit = (init: NewFormInit): EditableProjectModel => ({
  name: "",
  description: "",
  repoUrl: "",
  targetBranches: [],
  fileExcludePatterns: [],
  tagNames: [],
  ruleIds: [],
  issueCategoryPrompts: init.issueCategories.map((item) => ({ ...item })),
  severityLevelPrompts: init.severityLevels.map((item) => ({ ...item }))
});

const toEditableModelFromDetail = (detail: ProjectDetail): EditableProjectModel => ({
  id: detail.id,
  name: detail.name,
  description: detail.description,
  repoUrl: detail.repoUrl,
  targetBranches: detail.targetBranches || [],
  fileExcludePatterns: detail.fileExcludePatterns || [],
  tagNames: detail.tags.map((item) => item.name),
  ruleIds: detail.rules.map((item) => item.id),
  issueCategoryPrompts: detail.issueCategoryPrompts.map((item) => ({ ...item })),
  severityLevelPrompts: detail.severityLevelPrompts.map((item) => ({ ...item }))
});

const loadRules = async () => {
  const rows = await projectManagementApi.listRules();
  rules.splice(0, rules.length, ...rows);
};

const loadNewFormInit = async () => {
  const data = await projectManagementApi.getNewFormInit();
  newFormInit.issueCategories = data.issueCategories;
  newFormInit.severityLevels = data.severityLevels;
};

const loadList = async () => {
  listState.loading = true;
  try {
    const tagIds = filters.tagIds.length > 0 ? filters.tagIds.join(",") : undefined;
    const data = await projectManagementApi.listProjects({
      page: listState.page,
      pageSize: listState.pageSize,
      name: filters.name,
      tagIds
    });
    listState.total = data.total;
    listState.items = data.items;
  } finally {
    listState.loading = false;
  }
};

const refreshListAfterMutation = async () => {
  await loadList();
};

const loadDetail = async (projectId: number) => {
  detailState.loading = true;
  try {
    detailState.detail = await projectManagementApi.getProjectDetail(projectId);
  } finally {
    detailState.loading = false;
  }
};

const loadPrDrawer = async (page: number, pageSize: number) => {
  if (!prDrawerState.projectId) {
    return;
  }
  prDrawerState.loading = true;
  try {
    prDrawerState.page = page;
    prDrawerState.pageSize = pageSize;
    const data = await projectManagementApi.listProjectPrs(prDrawerState.projectId, {
      page,
      pageSize,
      status: prDrawerState.filters.status || undefined,
      keyword: prDrawerState.filters.keyword || undefined
    });
    prDrawerState.total = data.total;
    prDrawerState.items = data.items;
  } finally {
    prDrawerState.loading = false;
  }
};

const loadIssuePrOptions = async (projectId: number) => {
  const data = await projectManagementApi.listProjectPrs(projectId, {
    page: 1,
    pageSize: 100
  });
  issueDrawerState.prOptions = data.items;
};

const loadIssueDrawer = async (page: number, pageSize: number) => {
  if (!issueDrawerState.projectId) {
    return;
  }
  issueDrawerState.loading = true;
  try {
    issueDrawerState.page = page;
    issueDrawerState.pageSize = pageSize;
    const data = await projectManagementApi.listProjectIssues(issueDrawerState.projectId, {
      page,
      pageSize,
      prId: issueDrawerState.filters.prId,
      categoryId: issueDrawerState.filters.categoryId,
      severityId: issueDrawerState.filters.severityId
    });
    issueDrawerState.total = data.total;
    issueDrawerState.items = data.items;
  } finally {
    issueDrawerState.loading = false;
  }
};

const openCreate = async () => {
  formState.mode = "create";
  formState.model = toEditableModelFromInit(newFormInit);
  formState.open = true;
};

const openEdit = async (projectId: number) => {
  const detail = await projectManagementApi.getProjectDetail(projectId);
  formState.mode = "edit";
  formState.model = toEditableModelFromDetail(detail);
  formState.open = true;
};

const openDetail = async (projectId: number) => {
  detailState.open = true;
  await loadDetail(projectId);
};

const closeDetail = () => {
  detailState.open = false;
};

const openPrDrawer = async (projectId: number) => {
  prDrawerState.open = true;
  prDrawerState.projectId = projectId;
  prDrawerState.page = 1;
  prDrawerState.pageSize = 20;
  prDrawerState.filters = { status: "", keyword: "" };
  await loadPrDrawer(prDrawerState.page, prDrawerState.pageSize);
};

const closePrDrawer = () => {
  prDrawerState.open = false;
};

const onPrFiltersChange = (nextFilters: { status: string; keyword: string }) => {
  prDrawerState.filters = nextFilters;
};

const onPrSearch = async () => {
  prDrawerState.page = 1;
  await loadPrDrawer(prDrawerState.page, prDrawerState.pageSize);
};

const onPrReset = async () => {
  prDrawerState.filters = { status: "", keyword: "" };
  prDrawerState.page = 1;
  await loadPrDrawer(prDrawerState.page, prDrawerState.pageSize);
};

const openIssueDrawer = async (projectId: number) => {
  issueDrawerState.open = true;
  issueDrawerState.projectId = projectId;
  issueDrawerState.page = 1;
  issueDrawerState.pageSize = 20;
  issueDrawerState.filters = { prId: undefined, categoryId: undefined, severityId: undefined };
  await Promise.all([loadIssuePrOptions(projectId), loadIssueDrawer(1, 20)]);
};

const openIssueDrawerByPr = async (record: ProjectPrItem) => {
  issueDrawerState.open = true;
  issueDrawerState.projectId = prDrawerState.projectId;
  issueDrawerState.page = 1;
  issueDrawerState.pageSize = 20;
  issueDrawerState.filters = {
    prId: record.id,
    categoryId: undefined,
    severityId: undefined
  };
  await Promise.all([loadIssuePrOptions(issueDrawerState.projectId), loadIssueDrawer(1, 20)]);
};

const closeIssueDrawer = () => {
  issueDrawerState.open = false;
};

const onIssueFiltersChange = (nextFilters: { prId?: number; categoryId?: number; severityId?: number }) => {
  issueDrawerState.filters = nextFilters;
};

const onIssueSearch = async () => {
  issueDrawerState.page = 1;
  await loadIssueDrawer(issueDrawerState.page, issueDrawerState.pageSize);
};

const onIssueReset = async () => {
  issueDrawerState.filters = { prId: undefined, categoryId: undefined, severityId: undefined };
  issueDrawerState.page = 1;
  await loadIssueDrawer(issueDrawerState.page, issueDrawerState.pageSize);
};

const openEditFromDetail = async () => {
  if (!detailState.detail) {
    return;
  }
  formState.mode = "edit";
  formState.model = toEditableModelFromDetail(detailState.detail);
  formState.open = true;
};

const closeForm = () => {
  formState.open = false;
};

const onSave = async (payload: ProjectFormPayload) => {
  formState.saving = true;
  try {
    let updatedDetail: ProjectDetail | null = null;
    if (formState.mode === "create") {
      updatedDetail = await projectManagementApi.createProject(payload);
      message.success("创建成功");
    } else if (formState.model.id) {
      updatedDetail = await projectManagementApi.updateProject(formState.model.id, payload);
      message.success("更新成功");
    }

    formState.open = false;
    await refreshListAfterMutation();

    if (updatedDetail && detailState.detail?.id === updatedDetail.id) {
      detailState.detail = updatedDetail;
    }
    if (updatedDetail && prDrawerState.open && prDrawerState.projectId === updatedDetail.id) {
      await loadPrDrawer(prDrawerState.page, prDrawerState.pageSize);
    }
    if (updatedDetail && issueDrawerState.open && issueDrawerState.projectId === updatedDetail.id) {
      await loadIssueDrawer(issueDrawerState.page, issueDrawerState.pageSize);
    }
  } catch (error) {
    const err = error as Error;
    message.error(err.message || "保存失败");
  } finally {
    formState.saving = false;
  }
};

const onDelete = async (projectId: number) => {
  try {
    await projectManagementApi.deleteProject(projectId);
    message.success("删除成功");
    await refreshListAfterMutation();
    if (detailState.detail?.id === projectId) {
      detailState.open = false;
      detailState.detail = null;
    }
    if (prDrawerState.projectId === projectId) {
      prDrawerState.open = false;
    }
    if (issueDrawerState.projectId === projectId) {
      issueDrawerState.open = false;
    }
  } catch (error) {
    const err = error as Error;
    message.error(err.message || "删除失败");
  }
};

const onSearch = async () => {
  listState.page = 1;
  await loadList();
};

const onReset = async () => {
  filters.name = "";
  filters.tagIds = [];
  listState.page = 1;
  await loadList();
};

const onPageChange = async (page: number, pageSize: number) => {
  listState.page = page;
  listState.pageSize = pageSize;
  await loadList();
};

let listAutoRefreshTimer: ReturnType<typeof setInterval> | null = null;

const startListAutoRefresh = () => {
  if (listAutoRefreshTimer) {
    clearInterval(listAutoRefreshTimer);
  }
  listAutoRefreshTimer = setInterval(() => {
    void loadList();
  }, 10_000);
};

const stopListAutoRefresh = () => {
  if (!listAutoRefreshTimer) {
    return;
  }
  clearInterval(listAutoRefreshTimer);
  listAutoRefreshTimer = null;
};

onMounted(async () => {
  try {
    await Promise.all([loadRules(), loadNewFormInit(), loadList()]);
    startListAutoRefresh();
  } catch (error) {
    const err = error as Error;
    message.error(err.message || "初始化失败");
  }
});

onUnmounted(() => {
  stopListAutoRefresh();
});
</script>

<style scoped>
.project-page {
  padding: 8px;
}

.hero {
  margin-bottom: 16px;
  padding: 18px;
  border-radius: 16px;
  background: linear-gradient(135deg, rgba(255, 224, 178, 0.65), rgba(187, 222, 251, 0.65));
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.hero h1 {
  margin: 0;
}

.hero p {
  margin: 6px 0 0;
  color: #50607a;
}
</style>
