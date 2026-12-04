package com.dukascopy.api;
import java.util.List; public interface IHistory { List<ITick> getTicks(Instrument i, long from, long to) throws JFException; }
