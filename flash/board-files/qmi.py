# QMI8658 IMU wrapper. C functions imported once at module load (the old
# version imported on every read, which the orient/launcher loop does often).
from waveshare_qmi import (
    init as _init,
    read_temperature as _read_temperature,
    read_acc_xyz as _read_acc_xyz,
    read_ae as _read_ae,
    read_gyro_xyz as _read_gyro_xyz,
    read_xyz as _read_xyz,
    read_xyz_raw as _read_xyz_raw,
    set_wake_on_motion as _set_wake_on_motion,
)


class QMI:
    """QMI8658 6-axis IMU sensor interface"""

    def __init__(self):
        _init()

    @property
    def temperature(self):
        return _read_temperature()

    def read_acc_xyz(self):
        return _read_acc_xyz()

    def read_ae(self):
        return _read_ae()

    def read_gyro_xyz(self):
        return _read_gyro_xyz()

    def read_xyz(self):
        return _read_xyz()

    def read_xyz_raw(self):
        return _read_xyz_raw()

    def set_wake_on_motion(self, enable):
        _set_wake_on_motion(enable)
