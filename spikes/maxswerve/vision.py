"""With FRCPY_TAGS naming a folder: a simulated PhotonVision camera on the front of the robot.

PhotonVision's VisionSystemSim is fed the chassis's place on mujocobiobuzz's floor, from the
server's SwerveBridge, and the robot's pose from the tags the camera sees is logged there beside
that place and the odometry's, by DataLogManager.
"""

import math

import wpilib
import wpilog
from photonlibpy import PhotonCamera, PhotonPoseEstimator
from photonlibpy.simulation import PhotonCameraSim, SimCameraProperties, VisionSystemSim
from robotpy_fields import Field, FieldTag
from wpimath import Pose2d, Pose3d, Rotation2d, Rotation3d, Transform3d, Translation3d

# 36h11 tags on a wall 8 m ahead of the robot's start, facing it, 0.5 m up and 1 m apart.
TAGS = [
    FieldTag(i + 1, Pose3d(8.0, y, 0.5, Rotation3d(0.0, 0.0, math.pi)))
    for i, y in enumerate((-1.0, 0.0, 1.0, 2.0, 3.0, 4.0))
]
# The camera 0.3 m ahead of the robot's centre and 0.25 m up, looking straight ahead.
ROBOT_TO_CAMERA = Transform3d(Translation3d(0.3, 0.0, 0.25), Rotation3d())


class Vision:
    def __init__(self, folder: str) -> None:
        wpilib.DataLogManager.start(folder)
        self.layout = Field("frcpy-tags", "2027", "none", None, 16.0, 8.0, "frc", TAGS)
        self.sim = VisionSystemSim("main")
        self.sim.addAprilTags(self.layout)
        self.camera = PhotonCamera("front")
        props = SimCameraProperties()
        props.setCalibrationFromFOV(960, 720, fovDiag=Rotation2d.from_degrees(90.0))
        # PhotonVision's example camera's error; no latency, so an estimate is of the place the
        # camera was given in the same cycle.
        props.setCalibError(0.25, 0.08)
        props.setFPS(50.0)
        # The layout given here is the one the camera's multi-tag pose is solved on, as
        # PhotonVision's own on a coprocessor; without it, it is the default field's.
        self.camera_sim = PhotonCameraSim(self.camera, props, self.layout)
        self.camera_sim.enableRawStream(False)
        self.camera_sim.enableProcessedStream(False)
        self.sim.addCamera(self.camera_sim, ROBOT_TO_CAMERA)
        self.estimator = PhotonPoseEstimator(self.layout, ROBOT_TO_CAMERA)
        log = wpilib.DataLogManager.get_log()
        # Each [x m, y m, yaw rad]; the vision entry adds the number of tags it used.
        self.true_entry = wpilog.DoubleArrayLogEntry(log, "/frcpy/true")
        self.odometry_entry = wpilog.DoubleArrayLogEntry(log, "/frcpy/odometry")
        self.vision_entry = wpilog.DoubleArrayLogEntry(log, "/frcpy/vision")
        self.true_pose = Pose2d()

    def simulation_update(self, true_pose: Pose2d) -> None:
        """Gives the camera's simulation where the robot is on the floor."""
        self.true_pose = true_pose
        self.sim.update(true_pose)

    def periodic(self, odometry: Pose2d) -> None:
        """Logs the true place, the odometry and each pose the camera's tags give."""
        t = self.true_pose
        self.true_entry.append([t.x, t.y, t.rotation().radians()])
        self.odometry_entry.append([odometry.x, odometry.y, odometry.rotation().radians()])
        for result in self.camera.getAllUnreadResults():
            estimate = self.estimator.estimateCoprocMultiTagPose(
                result
            ) or self.estimator.estimateLowestAmbiguityPose(result)
            if estimate is None:
                continue
            p = estimate.estimatedPose.to_pose2d()
            self.vision_entry.append(
                [p.x, p.y, p.rotation().radians(), float(len(estimate.targetsUsed))]
            )
