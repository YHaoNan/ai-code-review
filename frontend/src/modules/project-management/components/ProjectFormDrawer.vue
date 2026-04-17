<template>
  <a-drawer
    :open="open"
    :title="title"
    width="760"
    :destroy-on-close="true"
    @close="emit('cancel')"
  >
    <a-form layout="vertical">
      <a-form-item label="项目名称" required>
        <a-input v-model:value="localModel.name" maxlength="100" />
      </a-form-item>
      <a-form-item label="仓库地址" required>
        <a-input v-model:value="localModel.repoUrl" />
      </a-form-item>
      <a-form-item label="目标分支（可动态创建）">
        <a-select
          v-model:value="localModel.targetBranches"
          mode="tags"
          :options="targetBranchOptions"
          placeholder="输入后回车创建分支名"
        />
      </a-form-item>
      <a-form-item label="文件排除规则（正则，一行一个）">
        <a-textarea v-model:value="fileExcludePatternsText" :rows="4" />
      </a-form-item>
      <a-form-item label="项目描述">
        <a-textarea v-model:value="localModel.description" :rows="3" />
      </a-form-item>
      <a-form-item label="标签（可动态创建）">
        <a-select
          v-model:value="localModel.tagNames"
          mode="tags"
          :options="tagOptions"
          placeholder="输入后回车创建"
        />
      </a-form-item>
      <a-form-item label="绑定 Rules">
        <div class="rule-grid">
          <a-card
            v-for="rule in selectedRules"
            :key="rule.id"
            size="small"
            class="rule-card"
            :title="rule.name"
          >
            <template #extra>
              <a-button type="link" danger size="small" @click="removeRule(rule.id)">移除</a-button>
            </template>
            <p class="rule-summary">{{ rule.summary }}</p>
          </a-card>
          <a-card size="small" class="rule-card add-rule-card" @click="rulePickerOpen = true">
            <div class="add-rule-inner">
              <span class="add-symbol">+</span>
              <span>新增规则</span>
            </div>
          </a-card>
        </div>
      </a-form-item>

      <a-card class="section-card" title="问题分类 Prompt（仅可编辑 prompt）" size="small">
        <a-space direction="vertical" style="width: 100%" :size="12">
          <div v-for="item in localModel.issueCategoryPrompts" :key="`ic-${item.issueCategoryId}`" class="prompt-row">
            <div class="prompt-header">
              <a-tag :color="item.color">{{ item.name }}</a-tag>
              <span class="prompt-id">ID: {{ item.issueCategoryId }}</span>
            </div>
            <a-textarea v-model:value="item.prompt" :rows="2" maxlength="2000" />
          </div>
        </a-space>
      </a-card>

      <a-card class="section-card" title="严重程度 Prompt（仅可编辑 prompt）" size="small">
        <a-space direction="vertical" style="width: 100%" :size="12">
          <div
            v-for="item in localModel.severityLevelPrompts"
            :key="`sv-${item.severityLevelId}`"
            class="prompt-row"
          >
            <div class="prompt-header">
              <a-tag :color="item.color">{{ item.name }}</a-tag>
              <span class="prompt-id">ID: {{ item.severityLevelId }}</span>
            </div>
            <a-textarea v-model:value="item.prompt" :rows="2" maxlength="2000" />
          </div>
        </a-space>
      </a-card>
    </a-form>

    <template #footer>
      <a-space>
        <a-button @click="emit('cancel')">取消</a-button>
        <a-button type="primary" :loading="saving" @click="onSubmit">保存</a-button>
      </a-space>
    </template>

    <a-modal
      v-model:open="rulePickerOpen"
      title="选择要绑定的 Rule"
      ok-text="添加"
      cancel-text="取消"
      :ok-button-props="{ disabled: selectedRuleToAdd === undefined }"
      @ok="confirmAddRule"
    >
      <a-select
        v-model:value="selectedRuleToAdd"
        style="width: 100%"
        :options="availableRuleOptions"
        placeholder="请选择规则"
      />
      <a-typography-text v-if="availableRuleOptions.length === 0" type="secondary" class="no-rule-tip">
        当前没有可添加的 Rule（已全部选中）。
      </a-typography-text>
    </a-modal>
  </a-drawer>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import type { RuleItem, ProjectFormPayload } from "../api/projectManagementApi";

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

const props = defineProps<{
  open: boolean;
  title: string;
  modelValue: EditableProjectModel;
  rules: RuleItem[];
  saving: boolean;
}>();

const emit = defineEmits<{
  save: [payload: ProjectFormPayload];
  cancel: [];
}>();

const localModel = reactive<EditableProjectModel>({
  id: undefined,
  name: "",
  description: "",
  repoUrl: "",
  targetBranches: [],
  fileExcludePatterns: [],
  tagNames: [],
  ruleIds: [],
  issueCategoryPrompts: [],
  severityLevelPrompts: []
});
const rulePickerOpen = ref(false);
const selectedRuleToAdd = ref<number | undefined>(undefined);
const fileExcludePatternsText = ref("");

watch(
  () => props.modelValue,
  (value) => {
    localModel.id = value.id;
    localModel.name = value.name;
    localModel.description = value.description;
    localModel.repoUrl = value.repoUrl;
    localModel.targetBranches = [...value.targetBranches];
    localModel.fileExcludePatterns = [...value.fileExcludePatterns];
    localModel.tagNames = [...value.tagNames];
    localModel.ruleIds = [...value.ruleIds];
    localModel.issueCategoryPrompts = value.issueCategoryPrompts.map((item) => ({ ...item }));
    localModel.severityLevelPrompts = value.severityLevelPrompts.map((item) => ({ ...item }));
    fileExcludePatternsText.value = localModel.fileExcludePatterns.join("\n");
  },
  { immediate: true, deep: true }
);

const ruleOptions = computed(() =>
  props.rules.map((item) => ({
    label: `${item.name} - ${item.summary}`,
    value: item.id
  }))
);
const selectedRules = computed(() =>
  props.rules.filter((item) => localModel.ruleIds.includes(item.id))
);
const availableRuleOptions = computed(() =>
  ruleOptions.value.filter((item) => !localModel.ruleIds.includes(item.value as number))
);

const tagOptions = computed(() =>
  localModel.tagNames.map((item) => ({
    label: item,
    value: item
  }))
);
const targetBranchOptions = computed(() =>
  localModel.targetBranches.map((item) => ({
    label: item,
    value: item
  }))
);

const onSubmit = () => {
  emit("save", {
    name: localModel.name,
    description: localModel.description,
    repoUrl: localModel.repoUrl,
    targetBranches: [...localModel.targetBranches],
    fileExcludePatterns: fileExcludePatternsText.value
      .split("\n")
      .map((item) => item.trim())
      .filter(Boolean),
    tagNames: [...localModel.tagNames],
    ruleIds: [...localModel.ruleIds],
    issueCategoryPrompts: localModel.issueCategoryPrompts.map((item) => ({
      issueCategoryId: item.issueCategoryId,
      prompt: item.prompt
    })),
    severityLevelPrompts: localModel.severityLevelPrompts.map((item) => ({
      severityLevelId: item.severityLevelId,
      prompt: item.prompt
    }))
  });
};

const removeRule = (ruleId: number) => {
  localModel.ruleIds = localModel.ruleIds.filter((id) => id !== ruleId);
};

const confirmAddRule = () => {
  if (selectedRuleToAdd.value === undefined) {
    return;
  }
  if (!localModel.ruleIds.includes(selectedRuleToAdd.value)) {
    localModel.ruleIds = [...localModel.ruleIds, selectedRuleToAdd.value];
  }
  selectedRuleToAdd.value = undefined;
  rulePickerOpen.value = false;
};
</script>

<style scoped>
.section-card {
  margin-bottom: 16px;
}

.rule-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.rule-card {
  min-height: 106px;
}

.rule-summary {
  margin: 0;
  color: #4f5a72;
  white-space: normal;
  word-break: break-word;
}

.add-rule-card {
  border: 1px dashed #bcc6da;
  cursor: pointer;
}

.add-rule-inner {
  min-height: 88px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  gap: 6px;
  color: #50607a;
}

.add-symbol {
  font-size: 28px;
  line-height: 1;
}

.no-rule-tip {
  display: inline-block;
  margin-top: 10px;
}

.prompt-row {
  border: 1px solid #eff2f8;
  border-radius: 10px;
  padding: 10px;
}

.prompt-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.prompt-id {
  font-size: 12px;
  color: #7d8599;
}
</style>
