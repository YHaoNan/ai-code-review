<template>
  <a-drawer :open="open" title="项目详情" width="760" @close="emit('close')">
    <a-skeleton :loading="loading" active>
      <a-card class="detail-card" :bordered="false">
        <template #title>
          <div class="card-head">
            <span>{{ detail?.name || "-" }}</span>
            <a-space>
              <a-tag color="blue">{{ detail?.repoProvider || "GITLAB" }}</a-tag>
              <a-button type="primary" @click="emit('edit')">编辑</a-button>
            </a-space>
          </div>
        </template>

        <a-descriptions :column="1" bordered size="small">
          <a-descriptions-item label="仓库地址">{{ detail?.repoUrl || "-" }}</a-descriptions-item>
          <a-descriptions-item label="目标分支">
            <a-space wrap>
              <a-tag v-for="branch in detail?.targetBranches || []" :key="branch" color="cyan">
                {{ branch }}
              </a-tag>
              <span v-if="!detail?.targetBranches?.length">-</span>
            </a-space>
          </a-descriptions-item>
          <a-descriptions-item label="文件排除规则">
            <div class="multiline">{{ (detail?.fileExcludePatterns || []).join("\n") || "-" }}</div>
          </a-descriptions-item>
          <a-descriptions-item label="描述">{{ detail?.description || "-" }}</a-descriptions-item>
          <a-descriptions-item label="标签">
            <a-space wrap>
              <a-tag v-for="tag in detail?.tags || []" :key="tag.id">{{ tag.name }}</a-tag>
            </a-space>
          </a-descriptions-item>
          <a-descriptions-item label="绑定 Rules">
            <a-space direction="vertical" style="width: 100%" :size="6">
              <div v-for="rule in detail?.rules || []" :key="rule.id" class="rule-line">
                <strong>{{ rule.name }}</strong>
                <span>{{ rule.summary }}</span>
              </div>
            </a-space>
          </a-descriptions-item>
        </a-descriptions>

        <a-card class="inner-card" title="问题分类 Prompt（只读）" size="small">
          <div v-for="row in detail?.issueCategoryPrompts || []" :key="row.issueCategoryId" class="prompt-item">
            <a-tag :color="row.color">{{ row.name }}</a-tag>
            <p>{{ row.prompt }}</p>
          </div>
        </a-card>

        <a-card class="inner-card" title="严重程度 Prompt（只读）" size="small">
          <div v-for="row in detail?.severityLevelPrompts || []" :key="row.severityLevelId" class="prompt-item">
            <a-tag :color="row.color">{{ row.name }}</a-tag>
            <p>{{ row.prompt }}</p>
          </div>
        </a-card>
      </a-card>
    </a-skeleton>
  </a-drawer>
</template>

<script setup lang="ts">
import type { ProjectDetail } from "../api/projectManagementApi";

defineProps<{
  open: boolean;
  loading: boolean;
  detail: ProjectDetail | null;
}>();

const emit = defineEmits<{
  close: [];
  edit: [];
}>();
</script>

<style scoped>
.detail-card {
  max-height: calc(100vh - 170px);
  overflow: auto;
}

.card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
}

.multiline {
  white-space: pre-wrap;
  word-break: break-word;
}

.rule-line {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.inner-card {
  margin: 14px 0;
}

.prompt-item {
  border: 1px solid #edf0f7;
  border-radius: 8px;
  padding: 10px;
  margin-bottom: 8px;
}

.prompt-item p {
  margin: 8px 0 0;
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
