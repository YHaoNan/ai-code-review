<template>
  <section class="config-page">
    <header class="hero">
      <h1>配置管理</h1>
      <p>在这里维护问题分类、严重程度、Rules 与其它全局配置。</p>
    </header>

    <a-tabs v-model:activeKey="activeTab" size="large">
      <a-tab-pane key="categories" tab="问题分类">
        <div class="tab-actions">
          <a-button type="primary" @click="openCategoryModal()">新增分类</a-button>
        </div>
        <a-spin :spinning="categoryResource.loading.value">
          <a-row :gutter="[16, 16]">
            <a-col v-for="item in categoryResource.items.value" :key="item.id" :xs="24" :md="12" :lg="8">
              <ConfigEntityCard :entity="item" @edit="openCategoryModal" @delete="onDeleteCategory" />
            </a-col>
          </a-row>
          <a-empty v-if="categoryResource.items.value.length === 0" description="暂无问题分类" />
        </a-spin>
      </a-tab-pane>

      <a-tab-pane key="severities" tab="严重程度">
        <div class="tab-actions">
          <a-button type="primary" @click="openSeverityModal()">新增严重程度</a-button>
        </div>
        <a-spin :spinning="severityResource.loading.value">
          <a-row :gutter="[16, 16]">
            <a-col v-for="item in severityResource.items.value" :key="item.id" :xs="24" :md="12" :lg="8">
              <ConfigEntityCard :entity="item" @edit="openSeverityModal" @delete="onDeleteSeverity" />
            </a-col>
          </a-row>
          <a-empty v-if="severityResource.items.value.length === 0" description="暂无严重程度分类" />
        </a-spin>
      </a-tab-pane>

      <a-tab-pane key="rules" tab="Rules 管理">
        <div class="tab-actions">
          <a-space>
            <a-input v-model:value="ruleQuery" allow-clear placeholder="按名称或简介检索" style="width: 220px" />
            <a-input v-model:value="ruleTagQuery" allow-clear placeholder="按标签检索" style="width: 180px" />
            <a-button @click="loadRules">检索</a-button>
          </a-space>
          <a-button type="primary" @click="openRulesModal()">新增 Rules</a-button>
        </div>
        <a-spin :spinning="rulesLoading">
          <a-row :gutter="[16, 16]">
            <a-col v-for="rule in rules" :key="rule.id" :xs="24" :md="12">
              <a-card class="rules-card" :bordered="false">
                <template #title>
                  <div class="rules-header">
                    <span class="rules-name">{{ rule.name }}</span>
                    <a-tag color="gold">引用 {{ rule.reference_count }}</a-tag>
                  </div>
                </template>
                <p class="summary">{{ rule.summary }}</p>
                <div class="tag-row">
                  <a-tag v-for="tag in rule.tags" :key="tag" color="blue">{{ tag }}</a-tag>
                </div>
                <p class="content-preview">{{ rule.content }}</p>
                <div class="actions">
                  <a-button size="small" @click="openRulesModal(rule)">编辑</a-button>
                  <a-popconfirm title="确认删除?" @confirm="onDeleteRule(rule)">
                    <a-button size="small" danger ghost>删除</a-button>
                  </a-popconfirm>
                </div>
              </a-card>
            </a-col>
          </a-row>
          <a-empty v-if="rules.length === 0" description="暂无 Rules" />
        </a-spin>
      </a-tab-pane>

      <a-tab-pane key="other" tab="其它配置">
        <a-card class="entity-card" :bordered="false">
          <a-form layout="vertical">
            <a-form-item label="ignorefiles（正则数组，每行一个）">
              <a-textarea v-model:value="ignorefilesText" :rows="8" />
            </a-form-item>
            <a-button type="primary" @click="saveIgnorefiles">保存</a-button>
          </a-form>
        </a-card>
      </a-tab-pane>
    </a-tabs>

    <ConfigEntityModal
      :open="categoryModalOpen"
      title="问题分类"
      :model-value="currentCategory"
      :color-options="colorOptions"
      @save="onSaveCategory"
      @cancel="categoryModalOpen = false"
    />
    <ConfigEntityModal
      :open="severityModalOpen"
      title="严重程度"
      :model-value="currentSeverity"
      :color-options="colorOptions"
      @save="onSaveSeverity"
      @cancel="severityModalOpen = false"
    />
    <RulesModal
      :open="rulesModalOpen"
      title="Rules"
      :model-value="currentRule"
      @save="onSaveRule"
      @cancel="rulesModalOpen = false"
    />
  </section>
</template>

<script setup>
import { onMounted, ref } from "vue";
import { message } from "ant-design-vue";

import { configApi } from "../api/configManagementApi";
import { useCrudResource } from "../composables/useCrudResource";
import ConfigEntityCard from "../components/ConfigEntityCard.vue";
import ConfigEntityModal from "../components/ConfigEntityModal.vue";
import RulesModal from "../components/RulesModal.vue";

const activeTab = ref("categories");

const colorOptions = ref([]);
const defaultColor = () => colorOptions.value?.[0]?.value || "#FF8A65";
const emptyEntity = () => ({ id: undefined, name: "", color: defaultColor(), prompt: "" });
const categoryModalOpen = ref(false);
const severityModalOpen = ref(false);
const currentCategory = ref(emptyEntity());
const currentSeverity = ref(emptyEntity());

const categoryResource = useCrudResource({
  list: () => configApi.listIssueCategories(),
  create: (payload) => configApi.createIssueCategory(payload),
  update: (id, payload) => configApi.updateIssueCategory(id, payload),
  remove: (id) => configApi.deleteIssueCategory(id),
  payloadBuilder: (state) => ({ name: state.name, color: state.color, prompt: state.prompt })
});

const severityResource = useCrudResource({
  list: () => configApi.listSeverityLevels(),
  create: (payload) => configApi.createSeverityLevel(payload),
  update: (id, payload) => configApi.updateSeverityLevel(id, payload),
  remove: (id) => configApi.deleteSeverityLevel(id),
  payloadBuilder: (state) => ({ name: state.name, color: state.color, prompt: state.prompt })
});

const rulesLoading = ref(false);
const rules = ref([]);
const rulesModalOpen = ref(false);
const currentRule = ref({
  id: undefined,
  name: "",
  summary: "",
  tags: [],
  exclude_file_patterns: [],
  content: ""
});
const ruleQuery = ref("");
const ruleTagQuery = ref("");

const ignorefilesText = ref("");

const loadColorDictionary = async () => {
  colorOptions.value = await configApi.listColorDictionary();
};

const loadRules = async () => {
  rulesLoading.value = true;
  try {
    rules.value = await configApi.listRules({ query: ruleQuery.value, tag: ruleTagQuery.value });
  } finally {
    rulesLoading.value = false;
  }
};

const loadIgnorefiles = async () => {
  const data = await configApi.getIgnorefiles();
  ignorefilesText.value = (data.value || []).join("\n");
};

const openCategoryModal = (item = undefined) => {
  currentCategory.value = item ? { ...item } : emptyEntity();
  categoryModalOpen.value = true;
};

const openSeverityModal = (item = undefined) => {
  currentSeverity.value = item ? { ...item } : emptyEntity();
  severityModalOpen.value = true;
};

const openRulesModal = (item = undefined) => {
  currentRule.value = item
    ? { ...item }
    : { id: undefined, name: "", summary: "", tags: [], exclude_file_patterns: [], content: "" };
  rulesModalOpen.value = true;
};

const onSaveCategory = async (formState) => {
  await categoryResource.save(formState);
  categoryModalOpen.value = false;
};

const onSaveSeverity = async (formState) => {
  await severityResource.save(formState);
  severityModalOpen.value = false;
};

const onDeleteCategory = async (id) => {
  await categoryResource.removeById(id);
};

const onDeleteSeverity = async (id) => {
  await severityResource.removeById(id);
};

const onSaveRule = async (formState) => {
  const payload = {
    name: formState.name,
    summary: formState.summary,
    tags: formState.tags || [],
    exclude_file_patterns: formState.exclude_file_patterns || [],
    content: formState.content
  };
  if (formState.id) {
    await configApi.updateRule(formState.id, payload);
    message.success("更新成功");
  } else {
    await configApi.createRule(payload);
    message.success("创建成功");
  }
  rulesModalOpen.value = false;
  await loadRules();
};

const onDeleteRule = async (rule) => {
  try {
    await configApi.deleteRule(rule.id);
    message.success("删除成功");
    await loadRules();
  } catch (error) {
    message.error(error?.response?.data?.error || "删除失败");
  }
};

const saveIgnorefiles = async () => {
  const list = ignorefilesText.value
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
  await configApi.updateIgnorefiles({ value: list });
  message.success("保存成功");
};

onMounted(async () => {
  await loadColorDictionary();
  await Promise.all([categoryResource.refresh(), severityResource.refresh(), loadRules(), loadIgnorefiles()]);
});
</script>

<style scoped>
.config-page {
  padding: 8px;
}

.hero {
  margin-bottom: 16px;
  padding: 18px;
  border-radius: 16px;
  background: linear-gradient(135deg, rgba(255, 224, 178, 0.65), rgba(187, 222, 251, 0.65));
}

.hero h1 {
  margin: 0;
}

.hero p {
  margin-top: 6px;
  color: #50607a;
}

.tab-actions {
  display: flex;
  justify-content: space-between;
  margin-bottom: 16px;
}

.entity-card {
  width: 100%;
  border-radius: 16px;
  box-shadow: 0 8px 20px rgba(21, 43, 77, 0.05);
  background: rgba(255, 255, 255, 0.9);
}

.rules-card {
  width: 520px;
  height: 360px;
  overflow: hidden;
  border-radius: 16px;
  box-shadow: 0 8px 20px rgba(21, 43, 77, 0.05);
  background: rgba(255, 255, 255, 0.9);
}

:deep(.rules-card .ant-card-body) {
  height: 260px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.rules-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.rules-name {
  min-width: 0;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  white-space: normal;
  word-break: break-word;
}

.summary {
  font-weight: 600;
  color: #36435b;
  margin-bottom: 8px;
  white-space: normal;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
}

.tag-row {
  margin-bottom: 8px;
  max-height: 56px;
  overflow: hidden;
  white-space: normal;
}

.content-preview {
  min-height: 56px;
  overflow: hidden;
  white-space: pre-wrap;
  word-break: break-word;
  color: #4f5a72;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 5;
}

.actions {
  margin-top: auto;
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
</style>
