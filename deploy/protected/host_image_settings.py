"""Pinned image entrypoint and Confidential Space launch settings."""

ARGV=['/usr/local/bin/python3','-I','-B','/opt/jakh-eval/launcher.py']
LABELS={'tee.launch_policy.allow_cmd_override':'false','tee.launch_policy.allow_capabilities':'false',
    'tee.launch_policy.allow_env_override':'','tee.launch_policy.allow_mount_destinations':'',
    'tee.launch_policy.monitoring_memory_allow':'never','tee.launch_policy.nonroot_container':'nonrootonly',
    'tee.launch_policy.log_redirect':'always'}
