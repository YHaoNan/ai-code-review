import { readFile } from "node:fs/promises";
import { resolve } from "node:path";

const target = resolve("src/modules/config-management/views/ConfigManagementPage.vue");
const content = await readFile(target, "utf-8");

const checks = [
  { name: "Tab: 问题分类", pattern: /tab="问题分类"/ },
  { name: "Tab: 严重程度", pattern: /tab="严重程度"/ },
  { name: "Tab: Rules 管理", pattern: /tab="Rules 管理"/ },
  { name: "Tab: 其它配置", pattern: /tab="其它配置"/ },
  { name: "颜色枚举选择", pattern: /:color-options="colorOptions"/ },
  { name: "卡片最大高度限制", pattern: /max-height:\s*420px/ },
  { name: "Rules 检索输入", pattern: /placeholder="按名称或简介检索"/ },
  { name: "ignorefiles 编辑区", pattern: /ignorefiles（正则数组，每行一个）/ }
];

const failed = checks.filter((item) => !item.pattern.test(content));

if (failed.length > 0) {
  console.error("Config management smoke check failed:");
  failed.forEach((item) => console.error(`- ${item.name}`));
  process.exit(1);
}

console.log("Config management smoke check passed.");
