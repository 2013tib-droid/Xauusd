#!/usr/bin/env bash
# Independent R1 re-audit Java probes. Synthetic mocked history only.
# Usage: run_java_probes.sh REPO_ROOT [API_JAR] [BASELINE_WORKTREE]
#   API_JAR: the official JForex-API-2.13.99.jar (SHA-256 bad5923e...6ac2). When omitted, a minimal
#            interface stub is generated from the signatures the exporter uses. The stub is NOT the
#            vendor artifact; results obtained with it do not verify vendor API compatibility.
#   BASELINE_WORKTREE: optional checkout of 726a2394 containing the original 27e7fe5 DesktopProbe.
set -euo pipefail
repo=$(cd "$1" && pwd); jar=${2:-}; base=${3:-}
work=$(mktemp -d)
if [ -z "$jar" ]; then
  api="$work/stub/com/dukascopy/api"; mkdir -p "$api"
  printf '%s\n' 'package com.dukascopy.api; import java.lang.annotation.*; @Retention(RetentionPolicy.RUNTIME) @Target(ElementType.FIELD) public @interface Configurable { String value(); }' > "$api/Configurable.java"
  printf '%s\n' 'package com.dukascopy.api; public class JFException extends Exception { public JFException(String m){super(m);} }' > "$api/JFException.java"
  printf '%s\n' 'package com.dukascopy.api; public enum Instrument { XAUUSD, EURUSD }' > "$api/Instrument.java"
  printf '%s\n' 'package com.dukascopy.api; public enum Period { ONE_MIN }' > "$api/Period.java"
  for i in IBar IAccount IMessage; do printf 'package com.dukascopy.api; public interface %s {}\n' "$i" > "$api/$i.java"; done
  printf '%s\n' 'package com.dukascopy.api; public interface ITick { long getTime(); double getBid(); double getAsk(); double getBidVolume(); double getAskVolume(); }' > "$api/ITick.java"
  printf '%s\n' 'package com.dukascopy.api; public interface IConsole { java.io.PrintStream getOut(); java.io.PrintStream getErr(); }' > "$api/IConsole.java"
  printf '%s\n' 'package com.dukascopy.api; public interface IHistory { java.util.List<ITick> getTicks(Instrument i, long from, long to) throws JFException; }' > "$api/IHistory.java"
  printf '%s\n' 'package com.dukascopy.api; public interface IContext { java.io.File getFilesDir(); java.util.Set<Instrument> getSubscribedInstruments(); IConsole getConsole(); IHistory getHistory(); boolean isStopped(); void stop(); }' > "$api/IContext.java"
  printf '%s\n' 'package com.dukascopy.api; public interface IStrategy { void onStart(IContext c) throws JFException; void onTick(Instrument i, ITick t) throws JFException; void onBar(Instrument i, Period p, IBar a, IBar b) throws JFException; void onMessage(IMessage m) throws JFException; void onAccount(IAccount a) throws JFException; void onStop() throws JFException; }' > "$api/IStrategy.java"
  mkdir "$work/stub-classes"; javac -d "$work/stub-classes" "$api"/*.java
  jar="$work/stub-classes"; echo "API: generated interface stub (vendor JAR not used)"
else
  echo "API: $(sha256sum "$jar")"
fi
if [ -n "$base" ]; then
  mkdir "$work/base"; javac --release 11 -cp "$jar" -d "$work/base" "$base/scripts/JForexHistoryExport.java" "$base/scripts/winprep_iqa/DesktopProbe.java"
  echo "== baseline + original DesktopProbe"; java -cp "$jar:$work/base" DesktopProbe "$work/base-out"
fi
mkdir "$work/c" "$work/i" "$work/p1" "$work/p2" "$work/p3"
javac --release 11 -cp "$jar" -d "$work/c" "$repo/scripts/JForexHistoryExport.java" "$repo/scripts/hdr2_r1_qa/JForexHistoryProbe.java" "$repo/scripts/winprep_iqa/DesktopProbe.java"
echo "== candidate developer probes"; java -cp "$jar:$work/c" JForexHistoryProbe "$work/p1"; java -cp "$jar:$work/c" DesktopProbe "$work/p2"
javac --release 11 -cp "$jar" -d "$work/i" "$repo/scripts/JForexHistoryExport.java" "$repo/scripts/winprep_r1_iqa/IndependentDesktopProbe.java"
echo "== candidate independent probe"; java -cp "$jar:$work/i" IndependentDesktopProbe "$work/p3"
