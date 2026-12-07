#
# Copyright (c) FIRST and other WPILib contributors.
# Open Source Software; you can modify and/or share it under the terms of
# the WPILib BSD license file in the root directory of this project.
#

import math
import os

import commands2
import commands2.sysid
import commands2.button
import wpilib
import wpilib.sysid
import wpimath
from wpimath import (
    DrivetrainSplineTrajectoryGenerator,
    PIDController,
    Pose2d,
    ProfiledPIDControllerRadians,
    Rotation2d,
    TrajectoryConfig,
    Translation2d,
)

from constants import AutoConstants, DriveConstants, OIConstants
from subsystems.drivesubsystem import DriveSubsystem
from swervecontrollercommand import SwerveControllerCommand


class RobotContainer:
    """
    This class is where the bulk of the robot should be declared. Since Command-based is a
    "declarative" paradigm, very little robot logic should actually be handled in the :class:`.Robot`
    periodic methods (other than the scheduler calls). Instead, the structure of the robot (including
    subsystems, commands, and button mappings) should be declared here.
    """

    def __init__(self) -> None:
        """The container for the robot. Contains subsystems, OI devices, and commands."""
        # The robot's subsystems
        self.robot_drive = DriveSubsystem()

        # The driver's controller
        self.driver_controller = wpilib.XboxController(
            OIConstants.DRIVER_CONTROLLER_PORT
        )

        # Configure the button bindings
        self.configure_button_bindings()

        # Configure default commands
        self.robot_drive.set_default_command(
            # The left stick controls translation of the robot.
            # Turning is controlled by the X axis of the right stick.
            commands2.RunCommand(
                lambda: self.robot_drive.drive(
                    -wpimath.apply_deadband(
                        self.driver_controller.get_left_y(), OIConstants.DRIVE_DEADBAND
                    ),
                    -wpimath.apply_deadband(
                        self.driver_controller.get_left_x(), OIConstants.DRIVE_DEADBAND
                    ),
                    -wpimath.apply_deadband(
                        self.driver_controller.get_right_x(), OIConstants.DRIVE_DEADBAND
                    ),
                    True,
                ),
                self.robot_drive,
            )
        )

        # With FRCPY_SYSID set, teleop runs SysId's tests on the drive once, each within the
        # 12 s frcserver's script keeps the robot enabled, and logs them with DataLogManager.
        # With FRCPY_PYKIT set as well, PyKit logs them instead: the test state through
        # record_state, and the motors as the drive's outputs.
        if os.environ.get("FRCPY_SYSID"):
            if os.environ.get("FRCPY_PYKIT"):
                from pykit.logger import Logger

                config = commands2.sysid.SysIdRoutine.Config(
                    record_state=lambda state: Logger.recordOutput(
                        "Drive/SysIdState",
                        wpilib.sysid.SysIdRoutineLog.state_enum_to_string(state),
                    )
                )
                log = self.robot_drive.log_drive_none
            else:
                wpilib.DataLogManager.start(os.environ["FRCPY_SYSID"])
                config = commands2.sysid.SysIdRoutine.Config()
                log = self.robot_drive.log_drive
            routine = commands2.sysid.SysIdRoutine(
                config,
                commands2.sysid.SysIdRoutine.Mechanism(
                    self.robot_drive.set_drive_volts,
                    log,
                    self.robot_drive,
                    "drive",
                ),
            )
            forward = commands2.sysid.SysIdRoutine.Direction.FORWARD
            reverse = commands2.sysid.SysIdRoutine.Direction.REVERSE
            self.robot_drive.set_default_command(
                commands2.cmd.sequence(
                    routine.quasistatic(forward).with_timeout(3.0),
                    commands2.cmd.wait_seconds(0.5),
                    routine.quasistatic(reverse).with_timeout(3.0),
                    commands2.cmd.wait_seconds(0.5),
                    routine.dynamic(forward).with_timeout(1.5),
                    commands2.cmd.wait_seconds(0.5),
                    routine.dynamic(reverse).with_timeout(1.5),
                    self.robot_drive.run(lambda: self.robot_drive.set_drive_volts(0.0)),
                )
            )

        # With FRCPY_PATH naming a folder, teleop follows PathPlanner's example paths Pickup and
        # then Score once, from Pickup's start, and DataLogManager logs there, with PathPlanner's
        # target and current poses from NetworkTables.
        if os.environ.get("FRCPY_PATH"):
            self.robot_drive.set_default_command(self.follow_paths(["Pickup", "Score"]))

    def follow_paths(self, names: list[str]) -> commands2.Command:
        """Configures PathPlanner's AutoBuilder for the drive and follows the named paths."""
        from pathplannerlib.auto import AutoBuilder
        from pathplannerlib.config import ModuleConfig, PIDConstants, RobotConfig
        from pathplannerlib.controller import PPHolonomicDriveController
        from pathplannerlib.path import PathPlannerPath

        from constants import ModuleConstants

        wpilib.DataLogManager.start(os.environ["FRCPY_PATH"])
        # The server's REV robot: 61 kg, and its moment of inertia a uniform 0.94 m square's,
        # assumed. The wheels' friction is the model's, 1.2; the drive motor's current limit is
        # configs.py's.
        config = RobotConfig(
            61.0,
            61.0 * (0.94**2 + 0.94**2) / 12,
            ModuleConfig(
                ModuleConstants.WHEEL_DIAMETER_METERS / 2,
                DriveConstants.MAX_SPEED_METERS_PER_SECOND,
                1.2,
                wpimath.DCMotor.neo(1).with_reduction(ModuleConstants.DRIVING_MOTOR_REDUCTION),
                50.0,
                1,
            ),
            list(DriveConstants.DRIVE_KINEMATICS.get_modules()),
        )
        AutoBuilder.configure(
            self.robot_drive.get_pose,
            self.robot_drive.reset_odometry,
            self.robot_drive.get_robot_relative_velocities,
            self.robot_drive.drive_robot_relative,
            PPHolonomicDriveController(PIDConstants(5.0, 0.0, 0.0), PIDConstants(5.0, 0.0, 0.0)),
            config,
            lambda: False,
            self.robot_drive,
        )
        paths = [PathPlannerPath.fromPathFile(name) for name in names]
        start = paths[0].getStartingHolonomicPose()
        return commands2.cmd.sequence(
            commands2.InstantCommand(lambda: self.robot_drive.reset_odometry(start)),
            *[AutoBuilder.followPath(path) for path in paths],
            self.robot_drive.run(lambda: self.robot_drive.drive(0, 0, 0, False)),
        )

    def configure_button_bindings(self) -> None:
        """
        Use this method to define your button->command mappings. Buttons can be
        created by instantiating a :class:`wpilib.GenericHID` or one of its
        subclasses (:class:`wpilib.Joystick` or :class:`wpilib.XboxController`),
        and then passing it to a :class:`commands2.button.JoystickButton`.
        """
        driver_hid = self.driver_controller.get_hid()

        commands2.button.JoystickButton(
            driver_hid, wpilib.XboxController.Button.RIGHT_BUMPER.value
        ).while_true(commands2.RunCommand(self.robot_drive.set_x, self.robot_drive))

        commands2.button.JoystickButton(
            driver_hid, wpilib.XboxController.Button.MENU.value
        ).on_true(
            commands2.InstantCommand(self.robot_drive.zero_heading, self.robot_drive)
        )

    def get_autonomous_command(self) -> commands2.Command:
        """Use this to pass the autonomous command to the main :class:`.Robot` class.

        :returns: the command to run in autonomous
        """
        # Create config for trajectory
        config = TrajectoryConfig(
            AutoConstants.MAX_SPEED_METERS_PER_SECOND,
            AutoConstants.MAX_ACCELERATION_METERS_PER_SECOND_SQUARED,
        )
        # Add kinematics to ensure max speed is actually obeyed
        config.set_kinematics(DriveConstants.DRIVE_KINEMATICS)

        # An example trajectory to follow. All units in meters.
        example_trajectory = DrivetrainSplineTrajectoryGenerator.generate(
            # Start at the origin facing the +X direction
            Pose2d(0, 0, Rotation2d(0)),
            # Pass through these two interior waypoints, making an 's' curve path
            [Translation2d(1, 1), Translation2d(2, -1)],
            # End 3 meters straight ahead of where we started, facing forward
            Pose2d(3, 0, Rotation2d(0)),
            config,
        )

        theta_controller = ProfiledPIDControllerRadians(
            AutoConstants.P_THETA_CONTROLLER,
            0,
            0,
            AutoConstants.THETA_CONTROLLER_CONSTRAINTS,
        )
        theta_controller.enable_continuous_input(-math.pi, math.pi)

        swerve_controller_command = SwerveControllerCommand(
            example_trajectory,
            self.robot_drive.get_pose,  # Functional interface to feed supplier
            DriveConstants.DRIVE_KINEMATICS,
            # Position controllers
            PIDController(AutoConstants.P_X_CONTROLLER, 0, 0),
            PIDController(AutoConstants.P_Y_CONTROLLER, 0, 0),
            theta_controller,
            self.robot_drive.set_module_states,
            self.robot_drive,
        )

        # Reset odometry to the starting pose of the trajectory.
        self.robot_drive.reset_odometry(example_trajectory.start().pose)

        # Run path following command, then stop at the end.
        return swerve_controller_command.and_then(
            commands2.InstantCommand(lambda: self.robot_drive.drive(0, 0, 0, False))
        )
