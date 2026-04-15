import { ref } from "vue";
import { message } from "ant-design-vue";

export function useCrudResource({ list, create, update, remove, payloadBuilder }) {
  const items = ref([]);
  const loading = ref(false);

  async function refresh(extra = undefined) {
    loading.value = true;
    try {
      items.value = await list(extra);
    } finally {
      loading.value = false;
    }
  }

  async function save(formState) {
    const payload = payloadBuilder(formState);
    if (formState.id) {
      await update(formState.id, payload);
      message.success("更新成功");
    } else {
      await create(payload);
      message.success("创建成功");
    }
    await refresh();
  }

  async function removeById(id) {
    await remove(id);
    message.success("删除成功");
    await refresh();
  }

  return { items, loading, refresh, save, removeById };
}
