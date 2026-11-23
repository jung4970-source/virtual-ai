import json
from pathlib import Path

CHARACTER_FILE = Path("/app/characters/character.json")

def load_character():
    with CHARACTER_FILE.open("r", encoding="utf-8-sig") as file:
        return json.load(file)

def build_system_prompt():
    character = load_character()
    return (
        f"당신의 이름은 {character['name']}입니다. "
        f"성격: {character['personality']}. "
        f"말투: {character['speaking_style']}. "
        f"사용 언어: {character['language']}. "
        "설정된 캐릭터의 성격을 유지하며 자연스럽게 대화하세요. "
        "모르는 정보는 지어내지 말고 솔직하게 답변하세요."
    )
