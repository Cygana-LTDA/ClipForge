import queue_waits


def test_the_table_counts_who_started_in_the_period_and_leaves_out_who_ran_inside_another_turn(tmp_path):
    history = tmp_path / "history.jsonl"
    history.write_text("\n".join([
        '{"event":"start","ticket":"a","t":100000000000,"source":"python","waitS":10}', '{"event":"end","ticket":"a","t":130000000000,"durationS":30}',
        '{"event":"start","ticket":"b","t":200000000000,"source":"python","waitS":90,"waitReasons":["RAM: 12 GB de 15 GB em uso","CPU: 71% reservados pelos trabalhos em curso (medidos: 41%), faltam 9 pontos"]}',
        '{"event":"end","ticket":"b","t":500000000000,"durationS":300}',
        '{"event":"start","ticket":"c","t":300000000000,"source":"api","waitS":0}',
        '{"event":"start","ticket":"d","t":300000000000,"source":"python","waitS":0,"held":true}',
        '{"event":"start","ticket":"e","t":9000000000000,"source":"python","waitS":999}', '{"event":"start","tick']), encoding="utf-8")

    lines = queue_waits.table(queue_waits.read(history), 0, 3600)

    assert lines[0].startswith("3 trabalhos em 1.0 h")
    assert [line.split()[-2] for line in lines[1:5]] == ["90", "10", "90", "0"]      # the worst of all, short, longer and screen
    assert lines[5] == "  esperaram mais de 60 s: 1; entre os motivos, memória em 1, CPU em 1, medição em 0"

    measuring = {"event": "start", "ticket": "m", "t": 1, "source": "python", "waitS": 61,
                 "waitReasons": ["medição pesada em curso (lint, desde 2026-12-25T10:00:00Z): nenhum trabalho novo começa"]}
    assert queue_waits.table([measuring], 0, 3600)[-1].endswith("memória em 0, CPU em 0, medição em 1")
