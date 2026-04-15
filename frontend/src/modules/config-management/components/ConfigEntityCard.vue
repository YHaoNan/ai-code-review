<template>
  <a-card class="entity-card" :bordered="false">
    <template #title>
      <div class="title-row">
        <span class="dot" :style="{ backgroundColor: entity.color }"></span>
        <span class="title-text">{{ entity.name }}</span>
      </div>
    </template>
    <p class="prompt">{{ entity.prompt }}</p>
    <div class="actions">
      <a-button size="small" @click="$emit('edit', entity)">编辑</a-button>
      <a-popconfirm title="确认删除?" @confirm="$emit('delete', entity.id)">
        <a-button size="small" danger ghost>删除</a-button>
      </a-popconfirm>
    </div>
  </a-card>
</template>

<script setup>
defineProps({
  entity: {
    type: Object,
    required: true
  }
});
defineEmits(["edit", "delete"]);
</script>

<style scoped>
.entity-card {
  width: 320px;
  height: 250px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  border-radius: 16px;
  box-shadow: 0 8px 20px rgba(21, 43, 77, 0.05);
  background: rgba(255, 255, 255, 0.92);
}

.title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.title-text {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  white-space: normal;
  word-break: break-word;
}

.dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
}

.prompt {
  min-height: 64px;
  overflow: hidden;
  color: #4f5a72;
  white-space: pre-wrap;
  word-break: break-word;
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
