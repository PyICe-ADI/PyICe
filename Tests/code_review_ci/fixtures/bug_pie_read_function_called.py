"""A P.I.E. test that substitutes the load channel's read behaviour."""
from PyICe.plugins.master_test_template import Master_Test_Template


class Test(Master_Test_Template):
    """Read the load current through a replacement read function."""

    def customize(self):
        channels = self.get_channels()
        self.reconfigure(read_function=channels["iload"].read(),
                         write_function=channels["iload"].write,
                         value=0.1)

    def collect(self):
        channels = self.get_channels()
        channels.log()
