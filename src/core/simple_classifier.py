"""基于关键词的学科分类器，支持 LLM 增强分类"""

import logging
import os

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

for key in list(os.environ.keys()):
    if 'proxy' in key.lower():
        os.environ.pop(key, None)

from enum import Enum

from src.utils.http_client import create_http_client, validate_chat_response

# 创建带重试机制的 HTTP 客户端（用于 LLM API 调用）
_llm_client = create_http_client(timeout=10.0, max_retries=3)


class SubjectType(Enum):
    MATH = "math"
    PHYSICS = "physics"
    CHEMISTRY = "chemistry"
    BIOLOGY = "biology"
    CHINESE = "chinese"
    ENGLISH = "english"
    HISTORY = "history"
    POLITICS = "politics"
    GEOGRAPHY = "geography"


class SubjectCategory(Enum):
    SCIENCE = "science"
    LIBERAL_ARTS = "liberal_arts"


SUBJECT_CONFIG = {
    SubjectType.MATH: {
        "label": "数学", "category": SubjectCategory.SCIENCE,
        "voice": "male-qn-qingse", "anim_type": "svg",
        "tag_class": "tag-math", "narrator_prefix": "同学你好，下面我来为你逐步讲解这道数学题。\n\n",
        "dashscope_voice": "male-qn-qingse",
    },
    SubjectType.PHYSICS: {
        "label": "物理", "category": SubjectCategory.SCIENCE,
        "voice": "male-qn-qingse", "anim_type": "svg",
        "tag_class": "tag-physics", "narrator_prefix": "同学你好，下面我来为你逐步讲解这道物理题。\n\n",
        "dashscope_voice": "male-qn-qingse",
    },
    SubjectType.CHEMISTRY: {
        "label": "化学", "category": SubjectCategory.SCIENCE,
        "voice": "male-qn-qingse", "anim_type": "svg",
        "tag_class": "tag-chemistry", "narrator_prefix": "同学你好，下面我来为你逐步讲解这道化学题。\n\n",
        "dashscope_voice": "male-qn-qingse",
    },
    SubjectType.BIOLOGY: {
        "label": "生物", "category": SubjectCategory.SCIENCE,
        "voice": "male-qn-qingse", "anim_type": "svg",
        "tag_class": "tag-biology", "narrator_prefix": "同学你好，下面我来为你逐步讲解这道生物题。\n\n",
        "dashscope_voice": "male-qn-qingse",
    },
    SubjectType.CHINESE: {
        "label": "语文", "category": SubjectCategory.LIBERAL_ARTS,
        "voice": "female-shaonv", "anim_type": "html",
        "tag_class": "tag-chinese", "narrator_prefix": "同学你好，下面我来为你详细分析这道语文题。\n\n",
        "dashscope_voice": "female-shaonv",
    },
    SubjectType.ENGLISH: {
        "label": "英语", "category": SubjectCategory.LIBERAL_ARTS,
        "voice": "female-shaonv", "anim_type": "html",
        "tag_class": "tag-english", "narrator_prefix": "同学你好，下面我来为你详细分析这道英语题。\n\n",
        "dashscope_voice": "female-shaonv",
    },
    SubjectType.HISTORY: {
        "label": "历史", "category": SubjectCategory.LIBERAL_ARTS,
        "voice": "female-shaonv", "anim_type": "html",
        "tag_class": "tag-history", "narrator_prefix": "同学你好，下面我来为你详细分析这道历史题。\n\n",
        "dashscope_voice": "female-shaonv",
    },
    SubjectType.POLITICS: {
        "label": "政治", "category": SubjectCategory.LIBERAL_ARTS,
        "voice": "female-shaonv", "anim_type": "html",
        "tag_class": "tag-politics", "narrator_prefix": "同学你好，下面我来为你详细分析这道政治题。\n\n",
        "dashscope_voice": "female-shaonv",
    },
    SubjectType.GEOGRAPHY: {
        "label": "地理", "category": SubjectCategory.LIBERAL_ARTS,
        "voice": "female-shaonv", "anim_type": "html",
        "tag_class": "tag-geography", "narrator_prefix": "同学你好，下面我来为你详细分析这道地理题。\n\n",
        "dashscope_voice": "female-shaonv",
    },
}


def get_category(subject: SubjectType) -> SubjectCategory:
    return SUBJECT_CONFIG[subject]["category"]


SUBJECT_KEYWORDS = {
    SubjectType.MATH: [
        "数学", "函数", "导数", "积分", "微分", "方程组", "不等式",
        "sin", "cos", "tan", "log", "ln", "f(x)", "△", "∠",
        "求证", "证明", "概率", "排列", "组合", "数列", "向量",
        "矩阵", "极限", "级数", "复数", "圆锥曲线", "椭圆", "双曲线",
        "抛物线", "二项式", "三角函数", "解析几何", "立体几何",
        "代数", "几何", "定理", "公理", "推论",
        "方程", "求解", "求值", "计算", "解方程", "已知", "求",
        "x²", "y²", "∫", "∑", "∏", "√", "²",
    ],
    SubjectType.PHYSICS: [
        "物理", "力", "速度", "加速度", "电场", "磁场", "电路", "光学",
        "牛顿", "动量", "能量", "功率", "电压", "电流", "电阻", "波长",
        "折射", "反射", "落体", "摩擦", "动能", "势能", "位移", "运动",
        "静止", "匀速", "变速", "圆周运动", "简谐运动", "波", "声",
        "热", "温度", "压强", "体积", "气体", "液体", "固体",
        "光", "凸透镜", "凹透镜", "平面镜", "焦距", "像距", "物距",
        "安培", "伏特", "欧姆", "库仑", "法拉", "亨利", "韦伯",
        "v=", "m/s", "kg", "N", "J", "W", "Hz",
    ],
    SubjectType.CHEMISTRY: [
        "化学", "反应", "摩尔", "溶液", "氧化", "还原", "酸碱",
        "分子", "原子", "离子", "化合物", "元素", "化学式", "方程式",
        "制取", "燃烧", "电离", "电解", "蒸馏", "萃取", "过滤",
        "沉淀", "气体", "液体", "固体", "晶体", "无水",
        "周期表", "周期律", "原子序数", "电子层", "化学键",
        "共价键", "离子键", "金属键", "氢键", "范德华力",
        "有机", "无机", "烃", "醇", "酸", "酯", "醛", "酮",
        "mol", "H₂", "O₂", "NaCl", "NaOH", "HCl", "H₂SO", "SO₂", "CO₂",
        "氧气", "氢气", "氮气", "氯气", "氨气",
    ],
    SubjectType.BIOLOGY: [
        "生物", "基因", "细胞", "遗传", "进化", "蛋白质", "DNA", "RNA",
        "光合作用", "呼吸作用", "生态", "种群", "群落",
        "酶", "细胞呼吸", "有丝分裂", "减数分裂", "受精",
        "孟德尔", "显性", "隐性", "基因型", "表现型",
        "细胞膜", "细胞核", "细胞质", "线粒体", "叶绿体",
        "核糖体", "内质网", "高尔基体", "溶酶体",
        "组织", "器官", "系统", "个体", "物种",
        "突变", "变异", "杂交", "自交", "测交",
        "双螺旋", "碱基", "核苷酸", "氨基酸",
    ],
    SubjectType.CHINESE: [
        "语文", "作文", "阅读理解", "诗", "词", "赋", "文言文", "古诗",
        "散文", "小说", "作者", "修辞", "比喻", "拟人", "排比", "赏析",
        "红楼梦", "西游记", "水浒传", "三国演义", "林黛玉", "贾宝玉",
        "李白", "杜甫", "白居易", "苏轼", "辛弃疾",
        "静夜思", "将进酒", "水调歌头", "念奴娇",
        "文言", "白话", "古文", "现代文",
        "标题", "含义", "主旨", "中心思想", "人物形象",
        "文章", "段落", "答题技巧",
    ],
    SubjectType.ENGLISH: [
        "英语", "翻译", "translate", "essay", "reading", "grammar",
        "vocabulary", "english", "单词", "语法", "完形填空",
        "english", "write", "letter", "passage", "text",
        "sentence", "paragraph", "article", "story",
        "the", "is", "are", "was", "were", "have", "has",
        "my", "your", "his", "her", "their", "our",
        "dream", "friend", "main idea", "correct answer",
        "英文", "英译汉", "汉译英", "阅读理解",
    ],
    SubjectType.HISTORY: [
        "历史", "朝代", "战争", "革命", "改革", "历史事件", "年代",
        "王朝", "帝国", "条约", "贞观", "开元", "康乾",
        "二战", "一战", "鸦片战争", "甲午战争", "抗日战争",
        "辛亥革命", "五四运动", "新文化运动", "洋务运动",
        "秦始皇", "汉武帝", "唐太宗", "宋太祖", "明太祖",
        "赤壁", "官渡", "淝水", "长平",
        "清朝", "明朝", "元朝", "宋朝", "唐朝", "隋朝",
        "汉朝", "秦朝", "战国", "春秋",
        "公元前", "公元", "世纪",
    ],
    SubjectType.POLITICS: [
        "政治", "马克思", "哲学", "唯物", "辩证", "社会主义",
        "民主", "法治", "人大", "政协", "经济制度",
        "人民代表大会", "政协", "国务院", "政府", "党",
        "物质", "意识", "实践", "认识", "矛盾", "发展",
        "价值观", "人生观", "世界观",
        "核心价值", "富强", "民主", "文明", "和谐",
        "自由", "平等", "公正", "法治",
        "爱国", "敬业", "诚信", "友善",
        "初级阶段", "基本路线", "改革开放",
        "市场经济", "宏观调控", "微观经济",
    ],
    SubjectType.GEOGRAPHY: [
        "地理", "气候", "地形", "河流", "大陆", "洋流", "经纬度",
        "板块", "等高线", "水循环", "人口分布",
        "季风", "降水", "气温", "气压", "风", "湿度",
        "平原", "高原", "山地", "丘陵", "盆地",
        "长江", "黄河", "珠江", "淮河", "松花江",
        "太平洋", "大西洋", "印度洋", "北冰洋",
        "城市化", "工业化", "环境问题", "污染",
        "资源", "能源", "矿产", "森林", "草原",
        "农业", "工业", "交通", "商业", "旅游",
    ],
}

HIGH_WEIGHT_KEYWORDS = {
    SubjectType.MATH: ["f(x)", "sin", "cos", "tan", "log", "ln", "导数", "积分", "微分", "方程组", "数列", "向量", "矩阵", "极限", "∫", "x²", "y²", "解方程", "求值"],
    SubjectType.PHYSICS: ["牛顿", "v=", "m/s", "kg", "动能", "势能", "折射", "反射", "落体", "摩擦", "位移", "加速度", "电场", "磁场", "电路"],
    SubjectType.CHEMISTRY: ["mol", "H₂", "O₂", "NaCl", "NaOH", "HCl", "H₂SO", "摩尔", "氧化", "还原", "电离", "电解", "化学方程式", "制取"],
    SubjectType.BIOLOGY: ["DNA", "RNA", "酶", "细胞呼吸", "光合作用", "基因", "遗传", "进化", "孟德尔", "有丝分裂", "减数分裂", "种群"],
    SubjectType.ENGLISH: ["translate", "essay", "english", "write", "letter", "passage", "the", "is", "are", "was", "were", "英文", "英语", "reading"],
    SubjectType.HISTORY: ["二战", "鸦片战争", "辛亥革命", "贞观", "朝代", "革命", "王朝", "条约", "公元前", "公元", "世纪"],
    SubjectType.POLITICS: ["马克思", "唯物", "辩证", "社会主义", "人民代表大会", "价值观", "物质", "意识", "实践", "认识"],
    SubjectType.GEOGRAPHY: ["季风", "洋流", "板块", "气候", "地形", "经纬度", "等高线", "水循环", "城市化"],
    SubjectType.CHINESE: ["红楼梦", "文言文", "古诗", "赏析", "修辞", "比喻", "拟人", "排比"],
}

SUBJECT_PRIORITY = [
    SubjectType.HISTORY,
    SubjectType.POLITICS,
    SubjectType.GEOGRAPHY,
    SubjectType.BIOLOGY,
    SubjectType.CHEMISTRY,
    SubjectType.PHYSICS,
    SubjectType.MATH,
    SubjectType.ENGLISH,
    SubjectType.CHINESE,
]


def classify(text: str) -> SubjectType:
    """根据关键词匹配判断学科类型，使用权重和优先级机制"""
    text_lower = text.lower()
    scores = {}
    for subj, kws in SUBJECT_KEYWORDS.items():
        base_score = sum(1 for kw in kws if kw.lower() in text_lower)
        high_weight = sum(2 for kw in HIGH_WEIGHT_KEYWORDS.get(subj, []) if kw.lower() in text_lower)
        scores[subj] = base_score + high_weight

    max_score = max(scores.values())
    if max_score == 0:
        return SubjectType.CHINESE

    candidates = [subj for subj, score in scores.items() if score == max_score]
    if len(candidates) == 1:
        return candidates[0]

    for subj in SUBJECT_PRIORITY:
        if subj in candidates:
            return subj

    return candidates[0]


def classify_with_llm(text: str, api_key: str) -> SubjectType:
    """用 qwen-plus 做 9 学科分类，失败时 fallback 到关键词分类"""
    try:
        resp = _llm_client.post(
            "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": "qwen3-max-2026-01-23",
                "temperature": 0,
                "max_tokens": 20,
                "messages": [
                    {"role": "system", "content": (
                        "你是学科分类器。根据题目内容，只回复以下之一：MATH, PHYSICS, CHEMISTRY, BIOLOGY, CHINESE, ENGLISH, HISTORY, POLITICS, GEOGRAPHY。不要回复其他内容。\n"
                        "示例：\n"
                        "题目：求函数f(x)=x²+1的导数 → MATH\n"
                        "题目：一个物体从10m高处自由落体 → PHYSICS\n"
                        "题目：NaCl溶液的电离方程式 → CHEMISTRY\n"
                        "题目：DNA双螺旋结构的特点 → BIOLOGY\n"
                        "题目：分析《红楼梦》中林黛玉的形象 → CHINESE\n"
                        "题目：将下列句子翻译成英文 → ENGLISH\n"
                        "题目：分析辛亥革命的历史意义 → HISTORY\n"
                        "题目：社会主义核心价值观的内涵 → POLITICS\n"
                        "题目：分析季风气候的成因 → GEOGRAPHY"
                    )},
                    {"role": "user", "content": text},
                ],
            },
            timeout=10,
        )
        result = validate_chat_response(resp.json(), "Qwen-Classifier").strip().upper()
        for member in SubjectType:
            if member.name in result or member.value.upper() in result:
                return member
        return classify(text)
    except Exception as e:
        logger.warning(f"LLM classification failed, falling back to keyword classification: {type(e).__name__}: {e}")
        return classify(text)
