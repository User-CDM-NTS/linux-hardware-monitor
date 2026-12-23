import os
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import unittest
from unittest.mock import patch, mock_open
import hardware_monitor_dev as d
import hardware_monitor_gui as g

app = g.QApplication.instance() or g.QApplication([])

class Tests(unittest.TestCase):
    def test_busy(self):
        d._previous_cpu = None
        with patch.object(d, "read_file", side_effect=[
                "cpu 100 0 0 900 0 0 0 0 0 0",
                "cpu 120 0 0 970 5 5 0 0 10 0",
                "cpu 200 0 0 990 5 5 0 0 10 0"]):
            self.assertIsNone(d.get_cpu_utilization_delta())
            self.assertEqual(d.get_cpu_utilization_delta(), 25)
            self.assertEqual(d.get_cpu_utilization_delta(), 80)

    def test_clocks(self):
        with patch.object(d.glob, "glob", return_value=list("abcde")), patch.object(
                d, "read_file", side_effect=[None,"1300000","1","4200000","0","1",None,"1","bad"]):
            self.assertEqual(d.get_cpu_frequency(), 2.75)

    def test_power(self):
        with patch("builtins.open", side_effect=PermissionError):
            self.assertIsNone(d.get_cpu_power())
            self.assertEqual(d.power_status, "Restricted")
        with patch.object(d.time, "monotonic", side_effect=[0,2,3]):
            for raw, result in [("100",None),("90000100",45),("0",None)]:
                with patch("builtins.open", mock_open(read_data=raw)):
                    self.assertEqual(d.get_cpu_power(), result)

    def test_missing_nvml(self):
        with patch.object(d, "nvml", None), patch.object(d, "get_gpu_vendor", return_value="NVIDIA"):
            w = g.HardwareMonitor()
            self.assertIsNone(w.gpu)
            w.close()

    def test_panels(self):
        for vendor in ["AMD","Intel","Unknown","NVIDIA"]:
            with patch.object(d,"get_gpu_vendor",return_value=vendor), patch.object(
                    d,"get_gpu_pci_info",return_value=None), patch.object(
                    d,"nvml") as nv, patch.object(d,"get_vram_usage_generic",return_value=(2,8)), patch.object(
                    d,"get_cpu_utilization_delta",return_value=37.5):
                nv.nvmlDeviceGetName.return_value = "test GPU"
                nv.nvmlDeviceGetMemoryInfo.return_value.total = 8*1024**3
                nv.nvmlDeviceGetTemperature.return_value = 48
                nv.nvmlDeviceGetClockInfo.return_value = 800
                nv.nvmlDeviceGetPowerUsage.return_value = 45000
                nv.nvmlDeviceGetUtilizationRates.return_value.gpu = 20
                w=g.HardwareMonitor()
                w.update_monitor()
                self.assertIn("37.5",w.cpu_utilization.text())
                if vendor=="NVIDIA":
                    self.assertIn("25%",w.vram_usage.text())
                with patch.object(d,"get_cpu_power",return_value=None), patch.object(
                        d,"power_status","Restricted"), patch.object(
                        w.power_sensor,"poll",side_effect=[((45.1,),True),((None,),False)]):
                    w.update_monitor()
                    self.assertEqual(w.cpu_power.text(),"45.1 W")
                    w.update_monitor()
                    self.assertEqual(w.cpu_power.text(),"N/A")
                w.timer.stop()
                w.close()

if __name__ == "__main__":
    unittest.main()
