"""Three-agent AutoGen workflow: Author -> Editor/revision -> Storyteller -> final review."""
import json
import logging
import os
import re
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
PROMPT_DIR = BASE_DIR / "prompts"
MAX_REVISIONS = 2
logger = logging.getLogger("story_workflow")


class WorkflowError(RuntimeError):
    pass


def _load_prompt(filename: str) -> str:
    return (PROMPT_DIR / filename).read_text(encoding="utf-8")


def _extract_text(task_result) -> str:
    """Get the last textual assistant message from an AutoGen TaskResult."""
    for message in reversed(task_result.messages):
        content = getattr(message, "content", None)
        if isinstance(content, str) and content.strip():
            return content.strip()
    raise WorkflowError("Agent returned no textual response.")


def _parse_json(text: str):
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start >= 0 and end > start:
            return json.loads(cleaned[start:end + 1])
        raise WorkflowError("Agent response was not valid JSON.")


def validate_request(data: dict):
    if not isinstance(data, dict):
        raise WorkflowError("Input must be a JSON object.")
    child = data.get("child")
    request = data.get("story_request")
    if not isinstance(child, dict) or not isinstance(request, dict):
        raise WorkflowError("Input must contain 'child' and 'story_request' objects.")
    for key in ("first_name", "age", "interests"):
        if key not in child:
            raise WorkflowError(f"Missing child field: {key}")
    for key in ("theme", "setting", "target_word_count"):
        if key not in request:
            raise WorkflowError(f"Missing story_request field: {key}")
    age = int(child["age"])
    target = int(request["target_word_count"])
    if not 3 <= age <= 12:
        raise WorkflowError("Child age must be between 3 and 12.")
    if not 100 <= target <= 1000:
        raise WorkflowError("target_word_count must be between 100 and 1000.")
    return data


def _word_count(text: str) -> int:
    return len(re.findall(r"\S+", text))


def _age_range(age: int) -> str:
    if age <= 5:
        return "3-5"
    if age <= 8:
        return "6-8"
    return "9-12"


async def _run(agent, task: str, label: str) -> str:
    logger.info("%s started", label)
    result = await agent.run(task=task)
    answer = _extract_text(result)
    logger.info("%s completed", label)
    return answer


async def generate_story(data: dict) -> dict:
    data = validate_request(data)
    api_key = os.getenv("AVALAI_API_KEY")
    if not api_key:
        raise WorkflowError("AVALAI_API_KEY is missing. Add it to the .env file.")
    base_url = os.getenv("AVALAI_BASE_URL", "https://api.avalai.ir/v1")
    model = os.getenv("AVALAI_MODEL", "gpt-4o-mini")

    # Import optional online dependencies only when online mode is requested.
    try:
        from autogen_agentchat.agents import AssistantAgent
        from autogen_ext.models.openai import OpenAIChatCompletionClient
    except ImportError as exc:
        raise WorkflowError("AutoGen packages are missing. Run: pip install -r requirements.txt") from exc

    client = OpenAIChatCompletionClient(
        model=model,
        api_key=api_key,
        base_url=base_url,
    )
    try:
        author = AssistantAgent(
            name="Author", model_client=client,
            system_message=_load_prompt("author.txt"),
        )
        editor = AssistantAgent(
            name="Editor", model_client=client,
            system_message=_load_prompt("editor.txt"),
        )
        storyteller = AssistantAgent(
            name="Storyteller", model_client=client,
            system_message=_load_prompt("storyteller.txt"),
        )

        request_text = json.dumps(data, ensure_ascii=False, indent=2)
        draft = await _run(author, "با توجه به درخواست زیر، پیش‌نویس داستان را در قالب JSON تولید کن.\n" + request_text, "Author")
        draft_obj = _parse_json(draft)
        if not isinstance(draft_obj, dict) or not draft_obj.get("story"):
            raise WorkflowError("Author did not return a JSON object containing story.")

        best_draft = draft_obj
        best_score = -1
        approved = False

        for revision in range(MAX_REVISIONS + 1):
            review_text = await _run(
                editor,
                "درخواست اصلی:\n" + request_text +
                "\nپیش‌نویس برای ارزیابی:\n" + json.dumps(best_draft, ensure_ascii=False) +
                "\nفقط JSON مطابق قرارداد پرامپت برگردان.",
                f"Editor review {revision + 1}",
            )
            review = _parse_json(review_text)
            score = int(review.get("score", 0))
            score = max(0, min(100, score))
            if score > best_score:
                best_score = score
                selected = best_draft
                selected_review = review
            approved = str(review.get("decision", "")).upper() == "APPROVE"
            logger.info("Editor score=%s decision=%s", score, review.get("decision"))
            if approved:
                selected = best_draft
                selected_review = review
                break
            if revision < MAX_REVISIONS:
                feedback = review.get("feedback", "داستان را با توجه به معیارها اصلاح کن.")
                revised = await _run(
                    author,
                    "این پیش‌نویس را فقط بر اساس بازخورد ویراستار اصلاح کن. شخصیت‌ها و درخواست اصلی حفظ شوند.\n"
                    + json.dumps(best_draft, ensure_ascii=False)
                    + "\nبازخورد ویراستار:\n" + str(feedback)
                    + "\nخروجی فقط JSON شامل title و story و moral باشد.",
                    f"Author revision {revision + 1}",
                )
                revised_obj = _parse_json(revised)
                if revised_obj.get("story"):
                    best_draft = revised_obj

        # Storyteller is not allowed to change plot, characters, moral, or ending.
        narrated_text = await _run(
            storyteller,
            "نسخه تأییدشده را برای بلندخوانی روان‌تر کن، بدون تغییر رویدادها، شخصیت‌ها، پیام و پایان.\n"
            + json.dumps(selected, ensure_ascii=False)
            + "\nدرخواست اصلی:\n" + request_text
            + "\nفقط JSON شامل title، story و moral برگردان.",
            "Storyteller",
        )
        narrated = _parse_json(narrated_text)
        final_story = narrated.get("story") or selected.get("story")
        final_title = narrated.get("title") or selected.get("title") or "داستان کودکانه"
        final_moral = selected.get("moral") or data["story_request"].get("moral", "")

        # Final editorial safety/content gate. If storyteller output fails, fall back to reviewed draft.
        final_review_text = await _run(
            editor,
            "نسخه داستانگو را با درخواست اصلی مقایسه کن. فقط ایمنی، حفظ رویدادها و رعایت محدودیت‌ها را بررسی کن.\n"
            + "درخواست:\n" + request_text
            + "\nداستان:\n" + final_story
            + "\nJSON با decision برابر APPROVE یا REJECT و feedback برگردان.",
            "Final editor review",
        )
        final_review = _parse_json(final_review_text)
        if str(final_review.get("decision", "")).upper() != "APPROVE":
            final_story = selected.get("story", final_story)
            final_title = selected.get("title", final_title)

        output = {
            "story_id": data.get("story_id", "custom_story"),
            "title": str(final_title),
            "story": str(final_story),
            "moral": str(final_moral),
            "age_range": _age_range(int(data["child"]["age"])),
        }
        return output
    finally:
        await client.close()


def generate_offline_demo(data: dict) -> dict:
    """Deterministic CLI/schema smoke test; it does not call an LLM or run AutoGen agents."""
    data = validate_request(data)
    child = data["child"]
    req = data["story_request"]
    name = str(child["first_name"])
    interests = " و ".join(map(str, child.get("interests", [])))
    character = child.get("favorite_character") or "دوست تازه"
    must_include = "، ".join(map(str, req.get("must_include", [])))
    moral = req.get("moral") or req.get("theme", "دوستی و همکاری")
    story = (
        f"یک روز {name} در {req['setting']} بود. او به {interests} علاقه داشت و همیشه دوست داشت چیزهای تازه کشف کند. "
        f"در همان روز، {character} از راه رسید و گفت: «برای حل یک مشکل به کمک تو نیاز دارم.» "
        f"{name} با دقت به حرف او گوش داد. آن‌ها درباره موضوع «{req['theme']}» صحبت کردند و تصمیم گرفتند با همکاری راهی پیدا کنند. "
        f"در مسیر، {must_include} هم به کمکشان آمدند. هر کدام پیشنهادی داد و آن‌ها با مهربانی و فکر کردن، مشکل را حل کردند. "
        f"وقتی کار تمام شد، {name} فهمید که کمک خواستن و همکاری کردن می‌تواند کارهای سخت را آسان‌تر کند. "
        f"دوستان تازه با لبخند به خانه برگشتند و برای ماجراجویی بعدی برنامه ریختند."
    )
    return {
        "story_id": data.get("story_id", "offline_demo"),
        "title": f"ماجرای {name} و دوستانش",
        "story": story,
        "moral": str(moral),
        "age_range": _age_range(int(child["age"])),
    }
