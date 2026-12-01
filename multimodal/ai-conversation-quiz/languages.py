"""언어별 설정.

새 언어를 추가하려면 LANGUAGES에 한 덩어리를 추가하면 됩니다.
- stt: 음성 인식 언어 코드 (ISO-639-1)
- teach: 출제자에게 주는 언어 설명
- rules: 출제 조건 (언어별로 다른 부분만)
- grading: 채점 기준 (언어별로 다른 부분만)
- tts: 모범답안을 읽어 줄 때의 발음 지시
- pronunciation: True면 모범답안의 한글 발음도 함께 만듭니다.
"""

LANGUAGES = {
    "영어": {
        "stt": "en",
        "teach": "미국과 영국에서 널리 쓰는 자연스러운 표준 영어를 가르쳐줘.",
        "rules": [
            "실제 원어민이 일상에서 쓰는 자연스러운 구어 표현으로 만들어줘.",
            "지나치게 격식 있는 표현이나 지역 속어는 피해줘.",
        ],
        "grading": [
            "시제, 관사(a, an, the), 주어-동사 수 일치가 적절한지 평가해.",
            "미국식·영국식 표현 차이는 모두 정답으로 인정해.",
        ],
        "tts": "Speak in clear, natural American English. Speak slightly slowly for a beginner.",
        "pronunciation": False,
    },
    "중국어": {
        "stt": "zh",
        "teach": "중국 본토에서 사용하는 자연스러운 표준 중국어를 가르쳐줘.",
        "rules": [
            "중국어는 간체자로 작성해.",
            "실제 중국인이 일상에서 사용하는 표현으로 만들어줘.",
        ],
        "grading": [
            "중국어 어순과 양사, 조사(了, 过, 的 등)의 사용이 적절한지 평가해.",
        ],
        "tts": "Speak in standard Mandarin Chinese (Putonghua) with natural tones. "
               "Speak slightly slowly for a beginner.",
        "pronunciation": False,
    },
    "스페인어": {
        "stt": "es",
        "teach": "스페인과 중남미에서 널리 이해되는 자연스러운 스페인어를 가르쳐줘.",
        "rules": [
            "특정 지역에서만 쓰는 속어는 피하고 널리 이해되는 표현을 사용해.",
        ],
        "grading": [
            "동사 활용, 시제, 성별 및 수 일치가 적절한지 평가해.",
            "스페인과 중남미의 자연스러운 표현 차이는 모두 정답으로 인정해.",
        ],
        "tts": "Speak in clear, natural Spanish with a neutral accent. Speak slightly slowly for a beginner.",
        "pronunciation": False,
    },
    "일본어": {
        "stt": "ja",
        "teach": "일본에서 실제 사용하는 자연스러운 표준 일본어를 가르쳐줘. "
                 "학습자는 히라가나와 가타카나를 아직 읽지 못해.",
        "rules": [
            "일본어는 한자, 히라가나, 가타카나를 사용해 작성해.",
            "초보자가 배우기 쉬운 정중한 표현(です, ます)을 우선해.",
            "한글 발음은 장음, 촉음, 조사 발음을 가능한 한 정확히 반영하고 띄어쓰기를 해줘.",
        ],
        "grading": [
            "조사(は, が, を, に 등)의 사용이 적절한지 평가해.",
            "동사 활용과 시제, 정중한 표현이 자연스러운지 평가해.",
        ],
        "tts": "Speak in standard Japanese as a native speaker with natural pitch accent. "
               "Speak slightly slowly for a beginner.",
        "pronunciation": True,
    },
    "프랑스어": {
        "stt": "fr",
        "teach": "프랑스에서 실제 사용하는 자연스러운 표준 프랑스어를 가르쳐줘.",
        "rules": [
            "초보자가 배우기 쉬운 문장을 우선해.",
            "한글 발음은 묵음, 연음(liaison), 비모음을 가능한 한 정확히 반영하고 띄어쓰기를 해줘.",
        ],
        "grading": [
            "동사 활용과 시제가 적절한지 평가해.",
            "명사의 성별과 관사(le, la, un, une 등), 형용사의 성수 일치가 적절한지 평가해.",
            "구어체와 문어체의 자연스러운 차이는 인정해.",
        ],
        "tts": "Speak in standard Metropolitan French as a native speaker with natural liaisons. "
               "Speak slightly slowly for a beginner.",
        "pronunciation": True,
    },
}

TOPICS = ["인사와 안부", "날씨", "카페 주문", "길 묻기", "약속 잡기",
          "취미", "식사", "학교와 직장", "쇼핑", "여행"]
