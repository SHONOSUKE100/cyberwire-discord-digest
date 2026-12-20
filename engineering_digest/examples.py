"""Fixed stories for CI, local preview and comparing Discord layouts, without network calls."""
from .models import Diagram, Editorial


def example(kind="learning"):
    if kind == "tech":
        return Editorial(
            title="Databricksの障害調査ツール「SLAyer」",
            overview="障害の調査から修正案までをAIが担い、採用するかは人が判断します。",
            points=["稼働率の低下を見つけると、複数のAIが原因の候補を検証します。",
                    "十分な証拠がそろうと、テストを添えた修正案を用意します。"],
            practical="自分のチームなら、AIに渡す情報と人が承認する範囲をどう分けますか？",
            detail="調査の途中経過はLakebase Postgresに保存します。人が原因を確認し、調査をやり直すよう伝えることもできます。",
            question="AIにコードの修正を任せるなら、どこで人が確認する？",
            diagram=Diagram(
                kind="process", title="障害対応、AIにどこまで任せる？",
                labels=["異常を発見", "原因を検証", "修正を提案", "人が承認"],
                icons=["alert", "search", "branch", "person"],
                caption="AIがテスト付きの修正案を作る。\n採用するかどうかは、人が決める。",
                notes=["サービスの稼働率が一時的に下がった時間帯を自動で探す。",
                       "原因を推測するAIと、その説を疑うAIが同じ記録を調べる。",
                       "根拠がそろったら、修正案に\n問題を再現するテストを添える。",
                       "担当者が変更をレビューする。本番環境への反映は自動化しない。"],
            ),
        )
    return Editorial(
        title="IPアドレスとルーティング",
        overview="ルーターはデータの宛先を見て、次に渡す相手を決めます。",
        points=["IPアドレスは、ネットワーク上での宛先を表します。",
                "経路表には、宛先の範囲ごとに次の送り先が載っています。"],
        practical="Wi-Fiにつながっても外のサイトが開けないときは、まずルーターまで通信できるか確認します。",
        detail="別のネットワークに送るとき、端末はまずルーターに渡します。途中にルーターが何台もある場合、それぞれが自分の経路表を見て次の行き先を選びます。図は途中の機器を省略しています。",
        question="家のWi-Fiにつながっても、外のサイトが開けないのはなぜ？",
        diagram=Diagram(
            kind="process", title="ルーターは何を見ている？",
            labels=["パソコン", "ルーター", "サーバー"],
            icons=["laptop", "router", "server"],
            caption="宛先のIPアドレスを見て、\n次にどこへ渡すかを決める。",
            notes=["外のサーバー宛てのデータを、\nまず家のルーターに渡す。",
                   "宛先のIPアドレスを経路表と照らし、\n次の送り先を選ぶ。",
                   "途中のルーターが順に中継し、\n宛先のサーバーがデータを受け取る。"],
        ),
    )


TECH_URL = "https://www.databricks.com/blog/using-lakebase-make-lakebase-more-reliable"
