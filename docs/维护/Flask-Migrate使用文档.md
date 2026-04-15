# Flask-Migrate 使用文档

本文档用于本项目后端数据库迁移维护，适用于 `Flask + Flask-SQLAlchemy + MySQL`。

## 1. 前置条件

1. 已在 `backend/.env` 配置数据库连接（`DB_HOST`/`DB_PORT`/`DB_USER`/`DB_PASSWORD`/`DB_NAME`）。
2. 已安装后端依赖：

```bash
cd backend
uv sync
```

## 2. 初始化迁移目录（仅首次）

在 `backend` 目录执行：

```bash
uv run flask --app run:app db init
```

执行后会生成 `backend/migrations/` 目录。

## 3. 生成迁移脚本

当你修改了 SQLAlchemy 模型后，执行：

```bash
uv run flask --app run:app db migrate -m "describe your change"
```

示例：

```bash
uv run flask --app run:app db migrate -m "add config management tables"
```

## 4. 执行迁移（升级数据库）

```bash
uv run flask --app run:app db upgrade
```

## 5. 回滚迁移

回滚一个版本：

```bash
uv run flask --app run:app db downgrade -1
```

回滚到指定 revision：

```bash
uv run flask --app run:app db downgrade <revision_id>
```

## 6. 查看迁移历史

```bash
uv run flask --app run:app db history
```

查看当前数据库版本：

```bash
uv run flask --app run:app db current
```

## 7. 本地初始化数据库（推荐流程）

开发新环境时建议按以下顺序：

```bash
cd backend
uv sync
uv run flask --app run:app db upgrade
```

这会把数据库结构同步到最新模型版本。

## 8. 注意事项

1. 不要在生产环境使用 `db.create_all()` 做结构管理，应统一通过迁移脚本管理。
2. 每次模型变更都应提交对应 migration 文件，避免环境漂移。
3. 合并分支后如果有多条头部迁移（multiple heads），先执行 merge migration 再升级。
