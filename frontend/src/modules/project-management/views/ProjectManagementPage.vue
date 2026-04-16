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
      @detail-pr="openDetailPr"
      @edit="openEdit"
      @delete="onDelete"
      @page-change="onPageChange"
    />

    <ProjectDetailDrawer
      :open="detailState.open"
      :loading="detailState.loading"
      :detail="detailState.detail"
      :active-tab="detailState.activeTab"
      :pr-loading="prState.loading"
      :pr-items="prState.items"
      :pr-total="prState.total"
      :pr-page="prState.page"
      :pr-page-size="prState.pageSize"
      @close="closeDetail"
      @edit="openEditFromDetail"
      @tab-change="onDetailTabChange"
      @pr-page-change="loadPrs"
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
import { computed, onMounted, reactive } from "vue";
import { message } from "ant-design-vue";

import {
  projectManagementApi,
  type NewFormInit,
  type ProjectDetail,
  type ProjectFormPayload,
  type ProjectListItem,
  type ProjectPrItem,
  type RuleItem
} from "../api/projectManagementApi";
import ProjectDetailDrawer from "../components/ProjectDetailDrawer.vue";
import ProjectFormDrawer from "../components/ProjectFormDrawer.vue";
import ProjectListTable from "../components/ProjectListTable.vue";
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
  activeTab: "detail" as "detail" | "pr",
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
    tagNames: [],
    ruleIds: [],
    issueCategoryPrompts: [],
    severityLevelPrompts: []
  } as EditableProjectModel
});

const prState = reactive({
  loading: false,
  projectId: 0,
  page: 1,
  pageSize: 20,
  total: 0,
  items: [] as ProjectPrItem[]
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
  tagNames: detail.tags.map((item) => item.name),
  ruleIds: detail.rules.map((item) => item.id),
  issueCategoryPrompts: detail.issueCategoryPrompts.map((item) => ({ ...item })),
  severityLevelPrompts: detail.severityLevelPrompts.map((item) => ({ ...item }))
});

const loadRules = async () => {
  const rows = await projectManagementApi.listRules();
  rules.splice(0, rules.length, ...rows);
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
  // 统一约束：发生状态变更后必须刷新列表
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

const loadPrs = async (page: number, pageSize: number) => {
  if (!prState.projectId) {
    return;
  }
  prState.loading = true;
  try {
    prState.page = page;
    prState.pageSize = pageSize;
    const data = await projectManagementApi.listProjectPrs(prState.projectId, page, pageSize);
    prState.total = data.total;
    prState.items = data.items;
  } finally {
    prState.loading = false;
  }
};

const openCreate = async () => {
  const init = await projectManagementApi.getNewFormInit();
  formState.mode = "create";
  formState.model = toEditableModelFromInit(init);
  formState.open = true;
};

const openEdit = async (projectId: number) => {
  const detail = await projectManagementApi.getProjectDetail(projectId);
  formState.mode = "edit";
  formState.model = toEditableModelFromDetail(detail);
  formState.open = true;
};

const openDetail = async (projectId: number) => {
  detailState.activeTab = "detail";
  detailState.open = true;
  prState.items = [];
  prState.total = 0;
  prState.projectId = projectId;
  await loadDetail(projectId);
};

const openDetailPr = async (projectId: number) => {
  detailState.activeTab = "pr";
  detailState.open = true;
  prState.items = [];
  prState.total = 0;
  prState.projectId = projectId;
  prState.page = 1;
  prState.pageSize = 20;
  await Promise.all([loadDetail(projectId), loadPrs(prState.page, prState.pageSize)]);
};

const closeDetail = () => {
  detailState.open = false;
};

const onDetailTabChange = async (tab: "detail" | "pr") => {
  detailState.activeTab = tab;
  if (tab === "pr" && detailState.detail?.id) {
    prState.projectId = detailState.detail.id;
    if (prState.items.length === 0) {
      prState.page = 1;
      prState.pageSize = 20;
      await loadPrs(prState.page, prState.pageSize);
    }
  }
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

    if (updatedDetail) {
      if (detailState.detail?.id === updatedDetail.id) {
        detailState.detail = updatedDetail;
      }
      if (detailState.activeTab === "pr") {
        prState.projectId = updatedDetail.id;
        await loadPrs(prState.page, prState.pageSize);
      }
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
      prState.items = [];
      prState.total = 0;
      prState.projectId = 0;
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

onMounted(async () => {
  try {
    await Promise.all([loadRules(), loadList()]);
  } catch (error) {
    const err = error as Error;
    message.error(err.message || "初始化失败");
  }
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
