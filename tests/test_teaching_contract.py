import json
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = REPO_ROOT / "skills" / "algorithm-coach"


def test_code_teaching_is_progressive_for_declared_beginners() -> None:
    skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
    protocol = (SKILL_ROOT / "references" / "coach-protocol.md").read_text(
        encoding="utf-8"
    )

    assert "不要因为算法逻辑已懂就推定" in skill
    assert "一次只引入一个新语法点或一个小代码片段" in skill
    assert "ACM 模式只改变程序入口契约" in skill
    assert "同一轮默认只出现一个需要用户理解的新代码块" in protocol
    assert "只有用户明确要求整合" in protocol


def test_default_prompt_names_a_determinate_catalog_problem() -> None:
    metadata = (SKILL_ROOT / "agents" / "openai.yaml").read_text(encoding="utf-8")
    prompt_line = next(
        line for line in metadata.splitlines() if line.strip().startswith("default_prompt:")
    )
    default_prompt = json.loads(prompt_line.split(":", 1)[1].strip())

    catalog = json.loads(
        (SKILL_ROOT / "assets" / "problem-bank.json").read_text(encoding="utf-8")
    )
    problem = next(item for item in catalog["problems"] if item["id"] == "first-true-index")

    assert "$algorithm-coach" in default_prompt
    assert problem["id"] in default_prompt
    assert problem["prompt"] in default_prompt


def test_explanation_mode_locks_the_information_value_contract() -> None:
    skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
    protocol = (SKILL_ROOT / "references" / "coach-protocol.md").read_text(
        encoding="utf-8"
    )

    assert "讲解模式的首次响应默认零提问" in skill
    assert "首轮由 Agent 直接指出第一个会改变解法的关键性质或决策" in skill
    assert "回答不是解锁后续内容的门槛" in skill

    assert "讲解模式首轮默认零提问" in protocol
    assert "先定位第一个会改变解法的性质或决策" in protocol
    assert "用户不回答也不能被当成扣住后续内容的理由" in protocol
