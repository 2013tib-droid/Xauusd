"""Compile the exporter against minimal test doubles and run the pinned desktop probe."""
from pathlib import Path
import shutil
import subprocess
import tempfile

STUBS = {
    "Configurable": "public @interface Configurable { String value(); }",
    "Instrument": "public enum Instrument { XAUUSD, EURUSD }",
    "ITick": """public interface ITick { long getTime(); double getBid(); double getAsk();
        double getBidVolume(); double getAskVolume(); }""",
    "IContext": """public interface IContext { java.io.File getFilesDir(); IHistory getHistory();
        IConsole getConsole(); java.util.Set<Instrument> getSubscribedInstruments();
        boolean isStopped(); void stop() throws JFException; }""",
    "IHistory": """public interface IHistory {
        java.util.List<ITick> getTicks(Instrument i, long from, long to) throws JFException; }""",
    "IConsole": "public interface IConsole { java.io.PrintStream getErr(); java.io.PrintStream getOut(); }",
    "JFException": "public class JFException extends Exception {}",
    "IStrategy": """public interface IStrategy {
        void onStart(IContext context) throws JFException; void onStop(); void onTick(Instrument i, ITick t);
        void onBar(Instrument i, Period p, IBar ask, IBar bid);
        void onMessage(IMessage m); void onAccount(IAccount a); }""",
    **{name: f"public interface {name} {{}}" for name in ("IAccount", "IBar", "IMessage", "Period")},
}


def main():
    with tempfile.TemporaryDirectory() as work:
        directory = Path(work)
        sources = []
        for name, source in STUBS.items():
            path = directory / f"{name}.java"
            path.write_text(f"package com.dukascopy.api;\n{source}\n", encoding="utf-8")
            sources.append(str(path))
        exporter = "scripts/JForexHistoryExport.java"
        probe = "scripts/winprep_iqa/DesktopProbe.java"
        javac = shutil.which("javac")
        if javac:
            compiler, version = [javac], lambda release: ["--release", release]
        else:
            compiler = ["java", "-m", "jdk.compiler/com.sun.tools.javac.Main"]
            version = lambda release: ["-source", release, "-target", release, "-Xlint:-options"]
        subprocess.run([*compiler, *version("8"), "-d", work, *sources, exporter], check=True)
        subprocess.run([*compiler, *version("11"), "-cp", work, "-d", work, probe], check=True)
        fixture = directory / "fixture"
        fixture.mkdir()
        subprocess.run(["java", "-cp", work, "DesktopProbe", str(fixture)], check=True)


if __name__ == "__main__":
    main()
