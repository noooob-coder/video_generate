"""
主程序入口
"""
import sys
from pathlib import Path
from dotenv import load_dotenv

# 加载.env文件
load_dotenv()

# 兼容从仓库根目录直接运行
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.core import ConfigManager
from src.models import ReviewStatus
from src.script_generator import ScriptGenerator, ScriptReviewer


def main():
    """主函数"""
    print("AI剧本生成系统")
    print("=" * 60)

    # 获取用户输入
    theme = input("\n请输入剧本主题: ").strip()

    if not theme:
        print("主题不能为空!")
        return

    config = ConfigManager().config
    review_cfg = config.get("review", {}) if isinstance(config, dict) else {}
    auto_approve = bool(review_cfg.get("auto_approve", False))
    max_retry = int(review_cfg.get("max_retry", 3))

    try:
        generator = ScriptGenerator()
        reviewer = ScriptReviewer()

        script = generator.generate(theme)
        if auto_approve:
            script.review_status = ReviewStatus.APPROVED
        else:
            for attempt in range(max_retry):
                status, feedback = reviewer.review(script)
                script.review_status = status
                script.review_feedback = feedback

                if status == ReviewStatus.APPROVED:
                    break

                script = generator.regenerate_with_feedback(script, feedback)

        print("\n" + "=" * 60)
        print("生成成功!")
        print(f"审核状态: {script.review_status}")
        if script.review_feedback:
            print(f"审核反馈: {script.review_feedback}")
        print("\n剧本内容:\n")
        print(script.content)
        print("=" * 60)

    except Exception as e:
        print(f"\n生成失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
