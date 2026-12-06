from PIL import Image


def test_photo_job_still_returns_results_and_removes_temporary_upload(tmp_path, monkeypatch):
    import api

    photo = tmp_path / "upload.png"
    Image.new("RGB", (32, 24), "white").save(photo)
    monkeypatch.setattr(
        api.engine,
        "image",
        lambda image, progress: {"width": image.width, "height": image.height, "objects": []},
    )
    key = api.create_job()
    try:
        api.run_photo(key, photo)
        assert api.jobs[key]["state"] == "done"
        assert api.jobs[key]["kind"] == "photo"
        assert api.jobs[key]["result"] == {"width": 32, "height": 24, "objects": []}
        assert not photo.exists()
    finally:
        api.jobs.pop(key, None)
