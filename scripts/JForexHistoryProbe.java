import com.dukascopy.api.*;

/** Retired historical entry point. Use the approved JForex exporter and desktop preparation. */
public class JForexHistoryProbe implements IStrategy {
    @Configurable("Legacy UTC date")
    public String day = "";

    @Configurable("Legacy approval")
    public String approval = "";

    @Configurable("Legacy environment")
    public String environment = "";

    @Override
    public void onStart(IContext context) throws JFException {
        try {
            context.getConsole().getErr().println("AUTHORIZATION_REQUIRED: legacy historical acquisition is disabled");
        } finally {
            context.stop();
        }
    }

    @Override public void onStop() {}
    @Override public void onTick(Instrument instrument, ITick tick) {}
    @Override public void onBar(Instrument instrument, Period period, IBar ask, IBar bid) {}
    @Override public void onMessage(IMessage message) {}
    @Override public void onAccount(IAccount account) {}
}
