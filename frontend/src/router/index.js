import { createRouter, createWebHistory } from "vue-router";

import AppLayout from "../layouts/AppLayout.vue";
import AdminOverviewPage from "../modules/admin-overview/views/AdminOverviewPage.vue";
import ConfigManagementPage from "../modules/config-management/views/ConfigManagementPage.vue";
import ProjectManagementPage from "../modules/project-management/views/ProjectManagementPage.vue";

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: "/",
      component: AppLayout,
      children: [
        {
          path: "",
          redirect: "/admin/overview"
        },
        {
          path: "admin/overview",
          name: "admin-overview",
          component: AdminOverviewPage
        },
        {
          path: "global-config/config-management",
          name: "config-management",
          component: ConfigManagementPage
        },
        {
          path: "project-management",
          name: "project-management",
          component: ProjectManagementPage
        }
      ]
    }
  ]
});

export default router;
