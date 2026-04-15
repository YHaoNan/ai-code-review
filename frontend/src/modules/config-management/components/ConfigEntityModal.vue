<template>
  <a-modal
    :open="open"
    :title="title"
    destroy-on-close
    @ok="onSubmit"
    @cancel="$emit('cancel')"
  >
    <a-form layout="vertical">
      <a-form-item label="名称" required>
        <a-input v-model:value="localState.name" maxlength="128" />
      </a-form-item>
      <a-form-item label="颜色" required>
        <a-select v-model:value="localState.color" placeholder="请选择颜色">
          <a-select-option v-for="option in colorOptions" :key="option.value" :value="option.value">
            <span class="color-option">
              <span class="swatch" :style="{ backgroundColor: option.value }"></span>
              {{ option.label }}
            </span>
          </a-select-option>
        </a-select>
      </a-form-item>
      <a-form-item label="Prompts" required>
        <a-textarea
          v-model:value="localState.prompt"
          :maxlength="2000"
          show-count
          :rows="6"
        />
      </a-form-item>
    </a-form>
  </a-modal>
</template>

<script setup>
import { reactive, watch } from "vue";

const props = defineProps({
  open: Boolean,
  title: String,
  modelValue: {
    type: Object,
    default: () => ({ id: undefined, name: "", color: "#FF8A65", prompt: "" })
  },
  colorOptions: {
    type: Array,
    default: () => []
  }
});

const emit = defineEmits(["save", "cancel"]);

const localState = reactive({ id: undefined, name: "", color: "#FF8A65", prompt: "" });

watch(
  () => props.modelValue,
  (value) => {
    Object.assign(localState, value || {});
    if (!localState.color && props.colorOptions.length > 0) {
      localState.color = props.colorOptions[0].value;
    }
  },
  { immediate: true, deep: true }
);

watch(
  () => props.colorOptions,
  (options) => {
    if ((!localState.color || localState.color === "#FF8A65") && options.length > 0) {
      localState.color = options[0].value;
    }
  },
  { immediate: true, deep: true }
);

const onSubmit = () => emit("save", { ...localState });
</script>

<style scoped>
.color-option {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.swatch {
  width: 12px;
  height: 12px;
  border-radius: 999px;
  border: 1px solid #d9dbe3;
}
</style>
