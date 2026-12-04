package com.dukascopy.api;
public interface IStrategy { void onStart(IContext c) throws JFException; void onTick(Instrument i, ITick t) throws JFException; void onBar(Instrument i, Period p, IBar a, IBar b) throws JFException; void onMessage(IMessage m) throws JFException; void onAccount(IAccount a) throws JFException; void onStop() throws JFException; }
