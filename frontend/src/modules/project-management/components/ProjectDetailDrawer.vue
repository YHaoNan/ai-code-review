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

        <a-tabs :active-key="activeTab" @change="(key) => emit('tabChange', key as 'detail' | 'pr')">
          <a-tab-pane key="detail" tab="详情">
            <a-descriptions :column="1" bordered size="small">
              <a-descriptions-item label="仓库地址">{{ detail?.repoUrl || "-" }}</a-descriptions-item>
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
          </a-tab-pane>

          <a-tab-pane key="pr" tab="PR列表">
            <a-table
              :data-source="prItems"
              :loading="prLoading"
              :pagination="false"
              :row-key="(record: ProjectPrItem) => record.id"
              size="middle"
              class="pr-table"
            >
              <a-table-column title="标题" key="title">
                <template #default="{ record }">
                  <div class="title-cell">{{ record.title }}</div>
                </template>
              </a-table-column>
              <a-table-column title="状态" data-index="status" key="status" width="120" />
              <a-table-column title="描述" key="description">
                <template #default="{ record }">
                  <div class="description-cell">{{ record.description || "-" }}</div>
                </template>
              </a-table-column>
              <a-table-column title="链接" key="url" width="90">
                <template #default="{ record }">
                  <a :href="record.url" target="_blank" rel="noreferrer">打开</a>
                </template>
              </a-table-column>
            </a-table>

            <div class="pager">
              <a-pagination
                :current="prPage"
                :page-size="prPageSize"
                :total="prTotal"
                show-size-changer
                :page-size-options="['10', '20', '50']"
                @change="(page, pageSize) => emit('prPageChange', page, pageSize)"
              />
            </div>
          </a-tab-pane>
        </a-tabs>
      </a-card>
    </a-skeleton>
  </a-drawer>
</template>

<script setup lang="ts">
import type { ProjectDetail, ProjectPrItem } from "../api/projectManagementApi";

defineProps<{
  open: boolean;
  loading: boolean;
  detail: ProjectDetail | null;
  activeTab: "detail" | "pr";
  prLoading: boolean;
  prItems: ProjectPrItem[];
  prTotal: number;
  prPage: number;
  prPageSize: number;
}>();

const emit = defineEmits<{
  close: [];
  edit: [];
  tabChange: [tab: "detail" | "pr"];
  prPageChange: [page: number, pageSize: number];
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

.pr-table {
  max-height: calc(100vh - 320px);
  overflow: auto;
}

.title-cell {
  max-width: 220px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.description-cell {
  max-width: 280px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pager {
  margin-top: 14px;
  display: flex;
  justify-content: flex-end;
}
</style>
