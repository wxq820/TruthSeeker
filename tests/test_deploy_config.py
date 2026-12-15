"""A7：部署配置静态校验（无需 Docker daemon，CI 可跑）。"""

from pathlib import Path

import yaml


def test_dockerfile_multistage_and_no_secrets():
    root = Path(__file__).parent.parent
    dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
    assert "AS frontend-build" in dockerfile
    assert "AS backend-runtime" in dockerfile
    assert "npm run build" in dockerfile
    assert '"backend.main:app"' in dockerfile
    assert "HEALTHCHECK" in dockerfile
    # 镜像里不能有真实 key 或 .env 文件
    assert "COPY .env " not in dockerfile
    assert "sk-" not in dockerfile


def test_dockerignore_excludes_secrets():
    root = Path(__file__).parent.parent
    ignore = (root / ".dockerignore").read_text(encoding="utf-8").splitlines()
    for pattern in (".env", "data/", "node_modules/", "tests/"):
        assert pattern in ignore


def test_compose_volumes_and_env():
    root = Path(__file__).parent.parent
    compose = yaml.safe_load((root / "docker-compose.yml").read_text(encoding="utf-8"))
    service = compose["services"]["truthseeker"]
    assert service["ports"] == ["8000:8000"]
    assert any("ts-data:/app/data" in v for v in service["volumes"])
    assert "ts-data" in compose["volumes"]
    env_file = service["env_file"]
    assert env_file == [{"path": ".env", "required": False}]


def test_deploy_doc_exists():
    root = Path(__file__).parent.parent
    doc = (root / "docs" / "DEPLOY.md").read_text(encoding="utf-8")
    assert "docker compose up -d --build" in doc
    assert "不出本机" in doc  # 诚实性要求
