"""司会者画面（スマホから進行を操作する仕組み）のテスト。

Render への通信は偽物に差し替えるので、ネットワークは使わない
（serve_local のテストだけ 127.0.0.1 で待ち受ける）。
"""

from __future__ import annotations

import json
import urllib.request

import pytest

from suzuleague.controller import GameController
from suzuleague.engine import GameEngine, GameError, State
from suzuleague.host import (
    HostRelay,
    TeamCodes,
    build_host_state,
    build_player_state,
    execute_command,
    http_base_from_cloud_host,
    next_action_label,
    serve_local,
)
from suzuleague.models import Question
from suzuleague.questions import QuestionSet


def make_engine() -> GameEngine:
    qs = QuestionSet([Question(i + 1, f"Q{i + 1}", 50, "テスト") for i in range(20)])
    return GameEngine(question_set=qs)


def advance_to(engine: GameEngine, state: State) -> None:
    while engine.state is not state:
        if engine.state in (State.ANSWERING, State.EXHIBITION_ANSWERING):
            engine.submit_answer(40)
        engine.advance()


class FakeTransport:
    def __init__(self) -> None:
        self.commands: list[dict] = []
        self.posted: list[dict] = []

    def queue(self, **command) -> None:
        command["seq"] = len(self.commands) + 1
        self.commands.append(command)

    def get_commands(self, after: int):
        latest = self.commands[-1]["seq"] if self.commands else 0
        return latest, [c for c in self.commands if c["seq"] > after]

    def post_state(self, state: dict) -> None:
        self.posted.append(state)


class TestHttpBase:
    @pytest.mark.parametrize(
        ("cloud_host", "expected"),
        [
            ("wss://suzuleague-cloud.onrender.com", "https://suzuleague-cloud.onrender.com"),
            ("ws://localhost:9080/", "http://localhost:9080"),
            ("https://example.com", "https://example.com"),
        ],
    )
    def test_converts_scheme(self, cloud_host, expected):
        assert http_base_from_cloud_host(cloud_host) == expected

    def test_rejects_garbage(self):
        with pytest.raises(ValueError):
            http_base_from_cloud_host("example.com")


class TestNextActionLabel:
    def test_labels_follow_the_game(self):
        engine = make_engine()
        assert next_action_label(engine) == "1チーム目を登場させる"
        advance_to(engine, State.QUESTION)
        assert next_action_label(engine) == "回答受付を始める"
        advance_to(engine, State.ROUND_RESULT)
        assert next_action_label(engine) == "2問目を出題する"

    def test_last_round_and_last_team(self):
        engine = make_engine()
        advance_to(engine, State.TEAM_RESULT)
        assert next_action_label(engine) == "次のチームを登場させる"
        for _ in range(3):
            engine.advance()
            advance_to(engine, State.TEAM_RESULT)
        assert next_action_label(engine) == "全体結果を出す"
        engine.advance()
        assert next_action_label(engine) is None


class TestBuildHostState:
    def test_idle(self):
        state = build_host_state(make_engine())
        assert state["state"] == 0
        assert state["team"] is None
        assert state["question"] is None
        assert len(state["teams"]) == 4
        assert state["finished"] is False

    def test_question_includes_correct_answer_for_the_host(self):
        engine = make_engine()
        advance_to(engine, State.QUESTION)
        state = build_host_state(engine)
        assert state["question"] == {"id": 1, "text": "Q1", "source": "テスト", "correct": 50}

    def test_waiting_for_answer(self):
        engine = make_engine()
        advance_to(engine, State.ANSWERING)
        state = build_host_state(engine)
        assert state["accepting_answer"] is True
        assert state["needs_answer"] is True
        engine.submit_answer(45)
        state = build_host_state(engine)
        assert state["needs_answer"] is False
        assert state["answer"] == 45

    def test_reveal_shows_result(self):
        engine = make_engine()
        advance_to(engine, State.ANSWERING)
        engine.submit_answer(30)
        engine.advance()
        result = build_host_state(engine)["result"]
        assert result["answer"] == 30
        assert result["damage"] == 20
        assert result["balloons_after"] == 80

    def test_finished_has_winners(self):
        engine = make_engine()
        advance_to(engine, State.FINISHED)
        state = build_host_state(engine)
        assert state["finished"] is True
        assert state["next_action"] is None
        # 全チーム同点なら全チームが優勝（登場順）
        assert [w["number"] for w in state["winners"]] == [t.number for t in engine.teams]
        assert state["player"]["winners"] == state["winners"]
        assert all(t["status"] == "クリア" for t in state["teams"])

    def test_no_winners_before_finished(self):
        engine = make_engine()
        advance_to(engine, State.TEAM_RESULT)
        assert build_host_state(engine)["winners"] == []

    def test_is_json_serializable(self):
        engine = make_engine()
        advance_to(engine, State.REVEAL)
        json.dumps(build_host_state(engine, {"seq": 1, "ok": True, "message": "x"}))


class TestExecuteCommand:
    def test_next(self):
        controller = GameController(make_engine())
        result = execute_command(controller, {"seq": 1, "type": "next", "expect_state": 0})
        assert result == {"seq": 1, "ok": True, "message": "「チーム紹介」に進みました"}

    def test_stale_next_is_ignored(self):
        """通信の遅れで「次へ」が二重に届いても、2段階進まない。"""
        controller = GameController(make_engine())
        execute_command(controller, {"seq": 1, "type": "next", "expect_state": 0})
        result = execute_command(controller, {"seq": 2, "type": "next", "expect_state": 0})
        assert result["ok"] is False
        assert controller.engine.state is State.TEAM_INTRO

    def test_next_without_answer_fails_gracefully(self):
        engine = make_engine()
        advance_to(engine, State.ANSWERING)
        result = execute_command(GameController(engine), {"seq": 1, "type": "next"})
        assert result["ok"] is False
        assert "回答" in result["message"]

    def test_answer(self):
        engine = make_engine()
        advance_to(engine, State.ANSWERING)
        result = execute_command(GameController(engine), {"type": "answer", "value": 77})
        assert result["ok"] is True
        assert engine.pending_answer == 77

    @pytest.mark.parametrize("value", [None, "50", 50.5, True, 101])
    def test_bad_answer(self, value):
        engine = make_engine()
        advance_to(engine, State.ANSWERING)
        result = execute_command(GameController(engine), {"type": "answer", "value": value})
        assert result["ok"] is False
        assert engine.pending_answer is None

    def test_resync(self):
        class RecordingBridge:
            resynced = 0

            def push(self, snapshot):
                pass

            def resync(self):
                self.resynced += 1

        bridge = RecordingBridge()
        result = execute_command(GameController(make_engine(), bridge), {"type": "resync"})
        assert result["ok"] is True
        assert bridge.resynced == 1

    def test_resync_offline_fails_gracefully(self):
        result = execute_command(GameController(make_engine()), {"type": "resync"})
        assert result["ok"] is False

    def test_player_cannot_resync(self):
        result = execute_command(
            GameController(make_engine()), {"type": "resync", "source": "player"}
        )
        assert result["ok"] is False

    def test_unknown_command(self):
        result = execute_command(GameController(make_engine()), {"type": "reset"})
        assert result["ok"] is False


class TestController:
    def test_push_error_does_not_stop_the_game(self):
        class BrokenBridge:
            def push(self, snapshot):
                raise OSError("network down")

        errors = []
        controller = GameController(make_engine(), BrokenBridge(), on_push_error=errors.append)
        controller.advance()
        assert controller.engine.state is State.TEAM_INTRO
        assert len(errors) == 1

    def test_answer_is_sent_without_touching_the_sequence(self):
        """回答が届いたら回答だけを送る（状態の送り直しはしない。Scratch のテンキーが出直すため）。"""

        class RecordingBridge:
            def __init__(self):
                self.pushed, self.answers = [], []

            def push(self, snapshot):
                self.pushed.append(snapshot)

            def push_answer(self, snapshot):
                self.answers.append(snapshot.answer)

        bridge = RecordingBridge()
        engine = make_engine()
        advance_to(engine, State.ANSWERING)
        controller = GameController(engine, bridge)
        controller.answer(45)
        controller.answer(62)  # 受付中は上書きできる
        assert bridge.answers == [45, 62]
        assert bridge.pushed == []
        controller.advance()
        assert bridge.pushed[-1].answer == 62

    def test_expect_state_mismatch(self):
        controller = GameController(make_engine())
        with pytest.raises(GameError):
            controller.advance(expect_state=3)

    def test_rejects_advance_right_after_previous_one(self):
        now = [100.0]
        controller = GameController(
            make_engine(), min_advance_interval=1.0, clock=lambda: now[0]
        )
        controller.advance()
        now[0] += 0.2  # 続けて押された
        with pytest.raises(GameError):
            controller.advance()
        assert controller.engine.state is State.TEAM_INTRO  # 進んでいない
        now[0] += 1.0  # 取り消されたあと、待ってから押し直せば進む
        controller.advance()
        assert controller.engine.state is State.QUESTION

    def test_holds_next_while_the_stage_plays_the_reveal(self):
        """正解発表の演出のあいだは進めない（大画面より先に、ほかの画面で正解が出ないように）。"""
        now = [100.0]
        engine = make_engine()
        advance_to(engine, State.ANSWERING)
        controller = GameController(engine, reveal_hold=15.0, clock=lambda: now[0])
        assert controller.hold_remaining() == 0  # 正解発表の前は待たない
        controller.answer(40)
        controller.advance()
        assert engine.state is State.REVEAL
        assert controller.hold_remaining() == 15.0
        now[0] += 13.2
        with pytest.raises(GameError, match="あと2秒"):
            controller.advance()
        assert engine.state is State.REVEAL
        now[0] += 1.8
        assert controller.hold_remaining() == 0
        controller.advance()
        assert engine.state is State.ROUND_RESULT
        assert controller.hold_remaining() == 0

    def test_no_hold_after_restart_in_reveal(self):
        """起動し直して正解発表から再開したときは、いつ発表したか分からないので待たせない。"""
        engine = make_engine()
        advance_to(engine, State.REVEAL)
        controller = GameController(engine, reveal_hold=15.0)
        assert controller.hold_remaining() == 0
        controller.advance()
        assert engine.state is State.ROUND_RESULT

    def test_no_interval_by_default(self):
        controller = GameController(make_engine())
        controller.advance()
        controller.advance()
        assert controller.engine.state is State.QUESTION


class TestHostRelay:
    def test_posts_the_result_to_players_when_the_hold_ends(self):
        """演出が終わったら、操作がなくても状態を送り直す（予備の回答画面に正解を出す）。"""
        now = [0.0]
        engine = make_engine()
        advance_to(engine, State.ANSWERING)
        controller = GameController(engine, reveal_hold=15.0, clock=lambda: now[0])
        transport = FakeTransport()
        relay = HostRelay(controller, transport, clock=lambda: now[0])
        controller.answer(40)
        controller.advance()
        relay.step()
        assert transport.posted[-1]["hold"] == 15
        assert transport.posted[-1]["player"]["result"] is None
        now[0] += 0.4
        relay.step()
        count = len(transport.posted)
        assert transport.posted[-1]["hold"] == 15  # 秒が変わらなければ送り直さない
        now[0] += 14.7
        relay.step()
        assert len(transport.posted) == count + 1
        assert transport.posted[-1]["hold"] == 0
        assert transport.posted[-1]["player"]["result"]["correct"] == 50

    def test_commands_queued_before_start_are_skipped(self):
        """裏方PCの再起動後に、古い「次へ」が一気に流れ込まない。"""
        transport = FakeTransport()
        transport.queue(type="next")
        transport.queue(type="next")
        relay = HostRelay(GameController(make_engine()), transport)
        relay.step()
        assert relay.controller.engine.state is State.IDLE
        assert transport.posted[-1]["state"] == 0

    def test_executes_new_commands_and_reports(self):
        transport = FakeTransport()
        seen = []
        relay = HostRelay(
            GameController(make_engine()), transport, on_command=lambda c, r: seen.append(r)
        )
        relay.step()
        transport.queue(type="next", expect_state=0)
        relay.step()
        assert relay.controller.engine.state is State.TEAM_INTRO
        assert transport.posted[-1]["state"] == 1
        assert transport.posted[-1]["last_command"]["seq"] == 1
        assert seen[0]["ok"] is True
        relay.step()  # 同じ操作を二度実行しない
        assert relay.controller.engine.state is State.TEAM_INTRO

    def test_player_answer_does_not_hide_host_result(self):
        """司会の操作の失敗が、同じときに届いた回答の結果で消えない。"""
        transport = FakeTransport()
        relay = HostRelay(
            GameController(make_engine()),
            transport,
            execute=lambda c: {"seq": c["seq"], "ok": c.get("source") == "player", "message": ""},
        )
        relay.step()
        assert transport.posted[-1]["host_command"] is None
        transport.queue(type="next")
        transport.queue(type="answer", source="player")
        relay.step()
        state = transport.posted[-1]
        assert (state["host_command"]["seq"], state["host_command"]["ok"]) == (1, False)
        assert (state["last_command"]["seq"], state["last_command"]["ok"]) == (2, True)

    def test_reposts_only_on_change_or_interval(self):
        transport = FakeTransport()
        now = [0.0]
        relay = HostRelay(
            GameController(make_engine()), transport, state_interval=2.0, clock=lambda: now[0]
        )
        relay.step()
        relay.step()
        assert len(transport.posted) == 1
        now[0] = 2.5  # 変化がなくても定期的に送る（スマホ側の「PCと接続中」表示のため）
        relay.step()
        assert len(transport.posted) == 2
        relay.controller.advance()  # CLIなど別の入口から進んでも送る
        relay.step()
        assert len(transport.posted) == 3


class TestServeLocal:
    def test_round_trip(self):
        controller = GameController(make_engine())
        server = serve_local(controller, port=0)
        base = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            with urllib.request.urlopen(base + "/host") as res:
                assert "司会者画面" in res.read().decode()
            req = urllib.request.Request(
                base + "/api/host/command",
                data=json.dumps({"type": "next", "expect_state": 0}).encode(),
                method="POST",
            )
            with urllib.request.urlopen(req) as res:
                body = json.loads(res.read())
            assert body["result"]["ok"] is True
            with urllib.request.urlopen(base + "/api/host/state") as res:
                state = json.loads(res.read())["state"]
            assert state["state"] == 1
            assert state["last_command"]["seq"] == body["seq"]
        finally:
            server.shutdown()


class TestTeamCodes:
    def test_four_digits_and_unique(self):
        values = iter([7, 7, 42, 9999, 123])  # 2回目の7は重複なので引き直す
        codes = TeamCodes([1, 2, 3, 4], randbelow=lambda n: next(values))
        assert [codes.for_team(n) for n in (1, 2, 3, 4)] == ["0007", "0042", "9999", "0123"]
        assert codes.for_team(5) is None


class TestPlayerState:
    def test_never_contains_correct_answer_before_reveal(self):
        """誰でも見られる状態なので、正解は発表まで入れない。"""
        engine = GameEngine(
            question_set=QuestionSet([Question(i + 1, f"Q{i + 1}", 87, "") for i in range(20)])
        )
        for target in (State.TEAM_INTRO, State.QUESTION, State.ANSWERING):
            advance_to(engine, target)
            assert "87" not in json.dumps(build_player_state(engine))
        assert build_player_state(engine)["revealed"] == 0
        engine.submit_answer(80)
        engine.advance()
        assert build_player_state(engine)["result"]["correct"] == 87
        assert build_player_state(engine)["revealed"] == 1

    def test_reveal_is_hidden_from_players_while_the_stage_plays_it(self):
        """演出のあいだは、正解も、正解との差が分かる残りバルーンも出さない。"""
        qs = QuestionSet([Question(i + 1, f"Q{i + 1}", 87, "テスト") for i in range(20)])
        engine = GameEngine(question_set=qs)
        advance_to(engine, State.ANSWERING)
        engine.submit_answer(40)
        engine.advance()  # 正解発表（47個割れて残り53）

        held = build_host_state(engine, hold_remaining=12.3)
        assert held["hold"] == 13
        assert held["result"]["correct"] == 87  # 司会者画面には出す（押したときだけ見える）
        player = held["player"]
        assert player["state"] == int(State.REVEAL)
        assert player["result"] is None
        assert "87" not in json.dumps(player)
        assert player["team"] == {"number": 1, "name": "チーム1", "balloons": 100, "failed": False}
        assert player["teams"][0] == {
            "number": 1, "name": "チーム1", "balloons": 100, "finished_rounds": 0, "status": "未挑戦"
        }
        assert player["revealed"] == 1  # 観客ランキング用の数は、発表した時点で進める

        shown = build_host_state(engine, hold_remaining=0)
        assert shown["hold"] == 0
        assert shown["player"]["result"]["correct"] == 87
        assert shown["player"]["team"]["balloons"] == 53
        assert shown["player"] == build_player_state(engine)

    def test_hidden_reveal_restores_balloons_before_a_perfect_bonus(self):
        qs = QuestionSet([Question(i + 1, f"Q{i + 1}", 50, "テスト") for i in range(20)])
        engine = GameEngine(question_set=qs, perfect_bonus=10)
        advance_to(engine, State.ANSWERING)
        engine.submit_answer(50)
        engine.advance()
        assert engine.current_team.balloons == 110
        assert build_player_state(engine, hold_reveal=True)["team"]["balloons"] == 100

    def test_host_state_carries_code_and_player_part(self):
        engine = make_engine()
        fixed = iter([1, 2, 3, 4])
        codes = TeamCodes([1, 2, 3, 4], randbelow=lambda n: next(fixed))
        assert build_host_state(engine, player_codes=codes)["player_code"] is None
        advance_to(engine, State.TEAM_INTRO)
        state = build_host_state(engine, player_codes=codes)
        assert state["player_code"] == "0001"
        assert state["player"] == build_player_state(engine)


class TestPlayerAnswer:
    def setup_method(self):
        self.engine = make_engine()
        fixed = iter([1111, 2222, 3333, 4444])
        self.codes = TeamCodes([1, 2, 3, 4], randbelow=lambda n: next(fixed))
        self.controller = GameController(self.engine)
        advance_to(self.engine, State.ANSWERING)

    def answer(self, **overrides):
        command = {"seq": 1, "type": "answer", "value": 45, "source": "player",
                   "code": "1111", "question_id": 1, **overrides}
        return execute_command(self.controller, command, self.codes)

    def test_accepted(self):
        result = self.answer()
        assert result["ok"] is True
        assert "出演者" in result["message"]
        assert self.engine.pending_answer == 45

    def test_other_teams_code_is_rejected(self):
        assert self.answer(code="2222")["ok"] is False
        assert self.engine.pending_answer is None

    def test_late_answer_to_previous_question_is_rejected(self):
        assert self.answer(question_id=99)["ok"] is False
        assert self.engine.pending_answer is None

    def test_players_cannot_advance(self):
        result = execute_command(
            self.controller, {"type": "next", "source": "player", "code": "1111"}, self.codes
        )
        assert result["ok"] is False
        assert self.engine.state is State.ANSWERING

    def test_rejected_without_codes(self):
        result = execute_command(
            self.controller, {"type": "answer", "value": 1, "source": "player"}, None
        )
        assert result["ok"] is False


class TestRehearsal:
    def test_host_state_tells_it_is_a_rehearsal(self):
        engine = GameEngine(question_set=QuestionSet.rehearsal())
        advance_to(engine, State.QUESTION)
        state = build_host_state(engine)
        assert state["rehearsal"] is True
        assert state["rounds_per_team"] == 2
        assert state["question"]["id"] == 91
        assert build_player_state(engine)["rounds_per_team"] == 2

    def test_team_result_comes_after_the_second_question(self):
        engine = GameEngine(question_set=QuestionSet.rehearsal())
        advance_to(engine, State.ROUND_RESULT)
        assert next_action_label(engine) == "2問目を出題する"
        engine.advance()
        advance_to(engine, State.ROUND_RESULT)
        assert next_action_label(engine) == "チーム結果を出す"

    def test_production_is_not_a_rehearsal(self):
        assert build_host_state(make_engine())["rehearsal"] is False
