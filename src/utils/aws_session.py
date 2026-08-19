"""AWS Session management with profile and region support."""

import boto3
from botocore.config import Config
from botocore.exceptions import ProfileNotFound, NoCredentialsError

from config.settings import settings
from src.utils.logger import setup_logger

logger = setup_logger(__name__)

_session = None


def get_aws_session() -> boto3.Session:
    """Get or create a cached AWS session.
    
    Returns:
        boto3.Session configured with profile and region from settings.
    
    Raises:
        SystemExit: If AWS credentials are not configured.
    """
    global _session
    if _session is not None:
        return _session

    try:
        _session = boto3.Session(
            profile_name=settings.AWS_PROFILE,
            region_name=settings.AWS_REGION,
        )
        # Validate credentials
        sts = _session.client("sts")
        identity = sts.get_caller_identity()
        logger.info(f"AWS session established — Account: {identity['Account']}, Region: {settings.AWS_REGION}")
        return _session
    except ProfileNotFound:
        logger.error(f"AWS profile '{settings.AWS_PROFILE}' not found. Check your ~/.aws/credentials file.")
        raise SystemExit(1)
    except NoCredentialsError:
        logger.error("AWS credentials not configured. Run 'aws configure' or set AWS_PROFILE in .env")
        raise SystemExit(1)


def get_aws_client(service_name: str, **kwargs) -> boto3.client:
    """Get an AWS service client with retry configuration.
    
    Args:
        service_name: AWS service name (e.g., 'cloudwatch', 'ce', 'lambda').
        **kwargs: Additional arguments passed to boto3.client().
    
    Returns:
        Configured boto3 client for the specified service.
    """
    session = get_aws_session()
    config = Config(
        retries={"max_attempts": 3, "mode": "adaptive"},
        connect_timeout=10,
        read_timeout=30,
    )
    return session.client(service_name, config=config, **kwargs)
