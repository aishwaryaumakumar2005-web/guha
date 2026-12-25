import json

import app.routes.extras as extras_routes

def _backup(tmp_path):
    path = tmp_path / "phase0-snapshot.json"
    path.write_text(json.dumps({"test": []}), encoding="utf-8")
    return path

def test_extras_restore_rejects_get(admin_client, tmp_path, monkeypatch):
    backup = _backup(tmp_path)
    monkeypatch.setattr(extras_routes, "get_backup_dir", lambda app: str(tmp_path))

    response = admin_client.get(f"/extras/backup/restore/{backup.name}")

    assert response.status_code == 405
    assert backup.exists()

def test_extras_restore_requires_server_confirmation(admin_client, tmp_path, monkeypatch):
    backup = _backup(tmp_path)
    restored = []
    monkeypatch.setattr(extras_routes, "get_backup_dir", lambda app: str(tmp_path))
    monkeypatch.setattr(extras_routes, "_restore_from_json", lambda path: restored.append(path) or (True, None))

    response = admin_client.post(
        f"/extras/backup/restore/{backup.name}",
        headers={"X-Requested-With": "fetch"},
    )

    assert response.status_code == 400
    assert response.get_json()["success"] is False
    assert restored == []
    assert backup.exists()

def test_extras_restore_accepts_confirmed_post(admin_client, tmp_path, monkeypatch):
    backup = _backup(tmp_path)
    restored = []
    monkeypatch.setattr(extras_routes, "get_backup_dir", lambda app: str(tmp_path))
    monkeypatch.setattr(extras_routes, "_restore_from_json", lambda path: restored.append(path) or (True, None))

    response = admin_client.post(
        f"/extras/backup/restore/{backup.name}",
        data={"confirm_restore": "RESTORE"},
        headers={"X-Requested-With": "fetch"},
    )

    assert response.status_code == 200
    assert response.get_json()["success"] is True
    assert restored == [str(backup)]
