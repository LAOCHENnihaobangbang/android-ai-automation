import json, uuid, shutil, time
from pathlib import Path

src = Path('C:/Users/idiot/Documents/android-ai-automation/data/jianying_draft_minimal_test')
draft_root = Path('C:/Users/idiot/AppData/Local/JianyingPro/User Data/Projects/com.lveditor.draft')
target = draft_root / 'AI测试'

if target.exists():
    shutil.rmtree(target)
shutil.copytree(src, target)
print(f'Copied to {target}')

index_file = draft_root / 'root_meta_info.json'
bak = draft_root / 'root_meta_info.json.bak2'
if not bak.exists():
    shutil.copy2(index_file, bak)

meta = json.loads(index_file.read_text(encoding='utf-8'))
now_us = int(time.time() * 1_000_000)

entry = {
    "draft_id": str(uuid.uuid4()).upper(),
    "draft_name": "AI测试_最小草稿",
    "draft_fold_path": str(target),
    "draft_json_file": str(target / "draft_content.json"),
    "draft_cover": str(target / "draft_cover.jpg"),
    "draft_root_path": str(draft_root),
    "tm_draft_create": now_us,
    "tm_draft_modified": now_us,
    "tm_duration": 0,
    "draft_is_invisible": False,
    "streaming_edit_draft_ready": True,
    "cloud_draft_cover": False, "cloud_draft_sync": False,
    "draft_cloud_last_action_download": False,
    "draft_cloud_purchase_info": "", "draft_cloud_template_id": "",
    "draft_cloud_tutorial_info": "", "draft_cloud_videocut_purchase_info": "",
    "draft_is_ai_shorts": False, "draft_is_cloud_temp_draft": False,
    "draft_is_web_article_video": False, "draft_new_version": "",
    "draft_type": "", "draft_web_article_video_enter_from": "",
    "tm_draft_cloud_completed": "", "tm_draft_cloud_entry_id": -1,
    "tm_draft_cloud_modified": 0, "tm_draft_cloud_parent_entry_id": -1,
    "tm_draft_cloud_space_id": -1, "tm_draft_cloud_user_id": -1,
    "tm_draft_removed": 0,
}

meta["all_draft_store"].append(entry)
index_file.write_text(json.dumps(meta, ensure_ascii=False), encoding='utf-8')
print('Registered. DONE. Open Jianying -> look for AI测试_最小草稿')
