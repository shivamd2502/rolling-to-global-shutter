"""rsgs: emulate a global shutter from a rolling-shutter camera (simulation, calibration, correction)."""
from .model import (blur_px, correction_factor, measured_speed, readout_shear_px_per_row,
                    scale_factor, true_speed)
from .simulate import render_frames
from .estimate import frame_shifts, speed_per_frame
from .correct import correct_frame
from .calibrate import fit_readout

__all__ = ["blur_px", "correction_factor", "measured_speed", "readout_shear_px_per_row", "scale_factor",
           "true_speed", "render_frames", "frame_shifts", "speed_per_frame", "correct_frame", "fit_readout"]
