"""A P.I.E. test whose results hook is misspelled, so it silently never runs."""
from PyICe.plugins.master_test_template import Master_Test_Template


class Test(Master_Test_Template):
    """Sweep the input voltage and check the output."""

    def collect(self):
        channels = self.get_channels()
        for vin in (3.0, 3.3, 3.6):
            channels.write("vin", vin)
            channels.log()

    def evalute_results(self):
        """Check that the output stayed within limits."""
        channels = self.get_channels()
        self.evaluate("vout_in_range", channels.read("vout"))
