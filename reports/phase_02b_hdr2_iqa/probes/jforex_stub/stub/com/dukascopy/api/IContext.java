package com.dukascopy.api;
import java.util.Set; import java.io.File; public interface IContext { Set<Instrument> getSubscribedInstruments(); File getFilesDir(); IHistory getHistory(); IConsole getConsole(); void stop(); }
