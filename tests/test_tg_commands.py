import json
import time
from datetime import date

from engine import tg_commands as tc

CFG = {"token": "TOK", "chat_id": "42"}
DAY = date(2026, 10, 13)


def upd(uid, text, chat=42, age=0):
    return {"update_id": uid, "message": {"chat": {"id": chat}, "text": text, "date": int(time.time()) - age}}


def run(tmp_path, updates, change=None, flag=False):
    (tmp_path / "logs").mkdir(exist_ok=True); (tmp_path / "logs" / "posts.jsonl").write_text("")
    if flag: (tmp_path / "PAUSE").write_text("x")
    sent, confirmed, changes = [], [], []
    def call(token, method, body):
        if "offset" in body: confirmed.append(body["offset"]); return {"result": []}
        return {"result": updates}
    n = tc.poll(CFG, tmp_path, call=call, send=lambda cfg, text: sent.append(text), change=change or (lambda *a: changes.append(a)), day=DAY)
    return n, sent, confirmed, changes


def test_pause_writes_the_flag_commits_it_and_confirms_the_command(tmp_path):
    n, sent, confirmed, changes = run(tmp_path, [upd(7, "/pause")])
    assert n == 1 and (tmp_path / "PAUSE").exists() and confirmed == [8] and sent[0].startswith("⏸ Paused")
    assert changes[0][1] == ["PAUSE"] and changes[0][3].startswith("pause posting")


def test_resume_removes_the_flag(tmp_path):
    n, sent, confirmed, changes = run(tmp_path, [upd(1, "/resume")], flag=True)
    assert not (tmp_path / "PAUSE").exists() and changes[0][2] == ["PAUSE"] and sent[0].startswith("▶️")


def test_pausing_twice_and_resuming_when_on_change_nothing(tmp_path):
    _, sent, _, changes = run(tmp_path, [upd(1, "/pause")], flag=True)
    assert sent[0].startswith("Already paused") and changes == []
    _, sent, _, changes = run(tmp_path / "b", [upd(1, "/resume")]) if (tmp_path / "b").mkdir() is None else None
    assert sent[0] == "Posting is already on." and changes == []


def test_strangers_are_ignored_but_their_updates_are_still_cleared(tmp_path):
    n, sent, confirmed, changes = run(tmp_path, [upd(5, "/pause", chat=999)])
    assert n == 0 and sent == [] and confirmed == [6] and not (tmp_path / "PAUSE").exists()


def test_old_commands_are_refused_and_unknown_text_gets_the_help_list(tmp_path):
    n, sent, _, changes = run(tmp_path, [upd(1, "/pause", age=13 * 3600), upd(2, "hello there")])
    assert "more than 12 hours old" in sent[0] and "/status" in sent[1] and changes == [] and not (tmp_path / "PAUSE").exists()


def test_status_says_whether_posting_is_on_and_what_went_out(tmp_path):
    n, sent, _, _ = run(tmp_path, [upd(1, "/status")])
    assert "Posting is on" in sent[0] and "Nothing posted yet today" in sent[0]
    (tmp_path / "logs" / "posts.jsonl").write_text(json.dumps({"date": "2026-10-13", "item": "x", "app": "waypoint", "status": "published"}) + "\n")
    assert "Posted on: Instagram" in tc.status(tmp_path, DAY)


def test_command_with_bot_name_suffix_is_understood(tmp_path):
    _, sent, _, _ = run(tmp_path, [upd(1, "/pause@Arthvan_bot")])
    assert sent[0].startswith("⏸ Paused")


def test_status_still_says_nothing_posted_after_only_the_personal_post(tmp_path):
    (tmp_path / "logs").mkdir(exist_ok=True)
    (tmp_path / "logs" / "posts.jsonl").write_text('{"date": "2026-10-13", "channel": "linkedin_personal", "item": "toc", "status": "published", "id": "u"}\n')
    t = tc.status(tmp_path, DAY)
    assert "Nothing posted yet today" in t and "LinkedIn personal post: out (toc)." in t


def _video_update(uid, size=5_000_000, caption="/xray canwe.ai hook"):
    return {"update_id": uid, "message": {"chat": {"id": 42}, "date": int(time.time()), "caption": caption,
                                           "video": {"file_id": "F1", "file_size": size, "mime_type": "video/mp4"}}}


def test_a_reel_video_gets_an_xray_and_is_confirmed_before_the_slow_part(tmp_path):
    sent, confirmed, seen = [], [], []
    def call(token, method, body):
        if "offset" in body: confirmed.append(body["offset"]); return {"result": []}
        return {"result": [_video_update(9)]}
    def xr(cfg, m, root, call=None, change=None):
        seen.append(confirmed[:]); return "🎬 Reel X-ray\n\nHOOK: ..."
    n = tc.poll(CFG, tmp_path, call=call, send=lambda cfg, t: sent.append(t), change=lambda *a: None, day=DAY, xray_fn=xr)
    assert n == 1 and seen == [[10]] and sent[0].startswith("🎬 Got the Reel") and sent[1].startswith("🎬 Reel X-ray")


def test_xray_reply_saves_the_breakdown_and_passes_the_note(tmp_path):
    changes, notes = [], []
    def fetch(cfg, fid, out, call): out.write_bytes(b"mp4"); return out
    def analyse(path, note): notes.append(note); return "HOOK: a question in 2 seconds"
    reply = tc.xray_reply(CFG, _video_update(1)["message"], tmp_path, call=None, change=lambda root, add, rm, msg: changes.append(add),
                          analyse=analyse, fetch=fetch)
    assert reply.startswith("🎬 Reel X-ray") and notes == ["canwe.ai hook"]
    saved = list((tmp_path / "logs" / "xray").glob("*.md"))
    assert len(saved) == 1 and "a question in 2 seconds" in saved[0].read_text() and changes[0][0].startswith("logs/xray/")


def test_xray_refuses_a_video_too_big_for_the_bot(tmp_path):
    reply = tc.xray_reply(CFG, _video_update(1, size=60_000_000)["message"], tmp_path, call=None, change=lambda *a: None,
                          analyse=lambda p, n: "x", fetch=lambda *a: None)
    assert "over 20 MB" in reply


def test_xray_upload_and_answer_with_a_fake_gemini(tmp_path):
    from engine import xray
    v = tmp_path / "r.mp4"; v.write_bytes(b"x" * 10)
    calls = []
    def req(url, data=None, headers=None, method="GET", timeout=180):
        calls.append(url)
        if url.endswith("/upload/v1beta/files"):
            return {"X-Goog-Upload-URL": "https://up/1"}, b""
        if url == "https://up/1":
            return {}, json.dumps({"file": {"name": "files/a", "uri": "https://f/a", "state": "ACTIVE", "mimeType": "video/mp4"}}).encode()
        return {}, json.dumps({"candidates": [{"content": {"parts": [{"text": "1. HOOK: big question"}]}}]}).encode()
    assert xray.analyse(v, "note", key="k", req=req) == "1. HOOK: big question" and calls[-1].endswith(":generateContent")


def test_an_intro_video_is_saved_under_its_piece_id_not_xrayed(tmp_path):
    """4 Nov 2026 (founder, test C): "intro <piece id>" caption = the founder's 10-second opening, kept for the splice."""
    sent, confirmed, changes, fetched = [], [], [], []
    def call(token, method, body):
        if "offset" in body: confirmed.append(body["offset"]); return {"result": []}
        return {"result": [_video_update(9, caption="Intro 2026-11-07-sglearning-short ")]}
    def fetch(cfg, file_id, out, call_):
        fetched.append(file_id); out.write_bytes(b"v" * 100); return out
    def xr(*a, **k):
        raise AssertionError("an intro must never be X-rayed")
    import functools
    intro = functools.partial(tc.intro_reply, fetch=fetch)
    n = tc.poll(CFG, tmp_path, call=call, send=lambda cfg, t: sent.append(t), change=lambda root, add, rm, msg: changes.append((add, msg)),
                day=DAY, xray_fn=xr, intro_fn=intro)
    assert n == 1 and confirmed == [10] and fetched == ["F1"]
    assert (tmp_path / "inbox" / "intro" / "2026-11-07-sglearning-short.mp4").read_bytes() == b"v" * 100
    assert changes == [(["inbox/intro/2026-11-07-sglearning-short.mp4"], "intro clip for 2026-11-07-sglearning-short")]
    assert sent[0].startswith("🎬 Intro for 2026-11-07-sglearning-short saved")
    assert tc.intro_id({"caption": "/xray canwe.ai"}) == "" and tc.intro_id({"caption": "intro 2026-11-07-arthvan-long"}) == "2026-11-07-arthvan-long"


def test_an_intro_too_big_for_the_bot_is_refused(tmp_path):
    m = _video_update(9, size=25_000_000, caption="intro 2026-11-07-sglearning-short")["message"]
    assert tc.intro_reply(CFG, m, tmp_path, fetch=lambda *a: None, change=lambda *a: None).startswith("🎬 That intro is over 20 MB")


def test_a_photo_captioned_li_and_a_date_is_saved_as_that_days_linkedin_picture(tmp_path):
    """Founder, 21 Nov 2026: he makes the picture for his LinkedIn post each evening."""
    from PIL import Image
    from engine import tg_commands as tg
    msg = {"chat": {"id": 7}, "caption": "li 2026-11-23", "photo": [{"file_id": "s", "file_size": 10}, {"file_id": "big", "file_size": 900}]}
    assert tg.li_day(msg) == "2026-11-23" and tg.picture_of(msg)["file_id"] == "big"
    assert tg.li_day({"caption": "intro 2026-11-23-arthvan-short"}) == "" and tg.picture_of({"text": "hi"}) == {}
    changed = []
    def fetch(cfg, file_id, out, call):
        Image.new("RGB", (3000, 3750), "navy").save(out, "PNG"); return out
    reply = tg.li_reply({"token": "t", "chat_id": 7}, msg, tmp_path, call=None, change=lambda root, add, rm, m: changed.append((add, m)), fetch=fetch)
    saved = tmp_path / "inbox" / "linkedin" / "2026-11-23.jpg"
    assert saved.exists() and Image.open(saved).size == (2400, 3000) and "saved" in reply
    assert changed == [(["inbox/linkedin/2026-11-23.jpg"], "linkedin picture for 2026-11-23")]


def test_a_photo_captioned_thumb_and_a_long_piece_id_is_saved_as_its_thumbnail(tmp_path):
    """22 Nov 2026: the founder sent 'thumb 2026-11-29-arthvan-long' to this bot and nothing took it."""
    from PIL import Image
    from engine import tg_commands as tg
    msg = {"chat": {"id": 7}, "caption": "thumb 2026-11-29-arthvan-long", "photo": [{"file_id": "big", "file_size": 900}]}
    assert tg.thumb_id(msg) == "2026-11-29-arthvan-long" and tg.thumb_id({"caption": "thumb 2026-11-29-arthvan-short"}) == ""   # only longs have one
    changed = []
    def fetch(cfg, file_id, out, call):
        Image.new("RGB", (1672, 941), "maroon").save(out, "PNG"); return out
    reply = tg.thumb_reply({"token": "t", "chat_id": 7}, msg, tmp_path, call=None, change=lambda root, add, rm, m: changed.append((add, m)), fetch=fetch)
    saved = tmp_path / "inbox" / "thumb" / "2026-11-29-arthvan-long.jpg"
    assert Image.open(saved).size == (1280, 720) and "saved" in reply
    assert changed == [(["inbox/thumb/2026-11-29-arthvan-long.jpg"], "thumbnail for 2026-11-29-arthvan-long")]



def test_a_video_captioned_clip_is_saved_for_the_videos_body_and_never_x_rayed(tmp_path):
    """28 Nov 2026: four Napoleon clips sent to this bot were watched as Reels instead of being kept."""
    from engine import tg_commands as tg
    assert tg.clip_id({"caption": "clip 2026-11-28-arthvan-short 3"}) == ("2026-11-28-arthvan-short", 3) and tg.clip_id({"caption": "nice clip"}) == ()
    calls, sent, kept = [], [], []
    def call(token, method, params=None):
        calls.append(method)
        if method == "getUpdates" and not (params or {}).get("offset"):
            return {"result": [{"update_id": 5, "message": {"chat": {"id": 1}, "caption": "Clip 2026-11-28-arthvan-short 2", "document": {"file_id": "f", "mime_type": "video/mp4", "file_size": 6_000_000}}}]}
        return {"result": []}
    def fetch(cfg, file_id, out, call):
        out.write_bytes(b"x" * 1000)
    n = tg.poll({"token": "t", "chat_id": 1}, tmp_path, call=call, send=lambda cfg, text: sent.append(text), change=lambda *a: kept.append(a[1]),
                xray_fn=lambda *a, **k: (_ for _ in ()).throw(AssertionError("a clip must not be X-rayed")),
                clip_fn=lambda cfg, m, root, call, change: tg.clip_reply(cfg, m, root, call=call, change=change, fetch=fetch))
    assert n == 1 and (tmp_path / "inbox" / "scenes" / "2026-11-28-arthvan-short" / "clip2.mp4").exists()
    assert "Clips in so far: 2" in sent[0] and kept == [["inbox/scenes/2026-11-28-arthvan-short/clip2.mp4"]]


def test_a_clip_with_no_caption_is_named_by_its_file_name():
    tg = tc
    # 30 Dec 2026: the founder sent 11 Dwarka clips named this way with no caption; they were X-rayed instead of saved
    doc = lambda n: {"document": {"file_name": n, "mime_type": "video/mp4", "file_id": "x"}}
    assert tg.clip_id(doc("clip 2028-02-01-arthvan-long 3.mp4")) == ("2028-02-01-arthvan-long", 3)
    assert tg.clip_id({"video": {"file_name": "clip_2028-02-01-arthvan-long_55.MP4"}}) == ("2028-02-01-arthvan-long", 55)
    assert tg.clip_id(doc("holiday.mp4")) == () and tg.clip_id(doc("clip 2028-02-01-arthvan-long 3.mp4") | {"caption": "look at this"}) == ()


def test_an_intro_sent_without_a_caption_is_known_by_its_file_name():
    from engine import tg_commands as t
    msg = {"document": {"file_name": "intro 2027-01-02-arthvan-long.mp4", "mime_type": "video/mp4"}}
    assert t.intro_id(msg) == "2027-01-02-arthvan-long"
    assert t.intro_id({"caption": "nice reel", "document": {"file_name": "intro 2027-01-02-arthvan-long.mp4"}}) == ""
