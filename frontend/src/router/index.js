import { createRouter, createWebHistory } from "vue-router";

import AppLayout from "../layouts/AppLayout.vue";
import ConfigManagementPage from "../modules/config-management/views/ConfigManagementPage.vue";

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: "/",
      component: AppLayout,
      children: [
        {
          path: "",
          redirect: "/global-config/config-management"
        },
        {
          path: "global-config/config-management",
          name: "config-management",
          component: ConfigManagementPage
        }
      ]
    }
  ]
});

export default router;
