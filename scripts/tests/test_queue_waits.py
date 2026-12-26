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
    assert queue_waits.table([measuring], 0, 3600)[-3].endswith("memória em 0, CPU em 0, medição em 1")


def test_the_minutes_of_each_reason_and_the_memory_declared_against_the_one_used():
    job = lambda ticket, **fields: {"event": "start", "ticket": ticket, "t": 1, "source": "python", "waitS": 0, "kind": "test-suite", "stage": "api rapida", **fields}
    end = lambda ticket, used, reserved: {"event": "end", "ticket": ticket, "t": 2, "durationS": 9, "peakRamMiB": used, "reservedRamMiB": reserved}
    lines = queue_waits.table([
        job("a", waitS=180, waitSecondsBy={"queue": 60.0, "cpu+ram": 120.0}), end("a", 900, 1000), job("b"), end("b", 1200, 1000),
        job("c", kind="measure-turn", stage=None), end("c", 700, 0), job("velho", waitS=300)], 0, 3600)
    start = next(i for i, line in enumerate(lines) if "minutos de espera" in line)
    assert lines[start].split("(")[1] == "3 no total); 1 trabalhos sem esse registro"
    assert [line.split() for line in lines[start + 1:start + 3]] == [["CPU", "e", "memória", "2.0", "min"], ["atrás", "de", "outro", "na", "fila", "1.0", "min"]]
    assert "3 de 4 trabalhos medidos" in lines[start + 3]
    assert [" ".join(line.split()) for line in lines[start + 4:]] == [
        "test-suite api 2 pediu 1000 usou 1050 maior 1200 passaram do pedido 1", "measure-turn 1 pediu 0 usou 700 maior 700 passaram do pedido 0"]
