"""A P.I.E. test that is meant to log one row per input voltage."""
from PyICe.plugins.master_test_template import Master_Test_Template


class Test(Master_Test_Template):
    """Sweep the input voltage and log every point."""

    def collect(self):
        channels = self.get_channels()
        for vin in (3.0, 3.3, 3.6, 4.0, 4.5):
            channels.write("vin", vin)
        channels.log()
