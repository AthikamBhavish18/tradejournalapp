# PRD §8 — "Backend as a Lambda container image, not a zip. pandas + numpy +
# SQLAlchemy pushes uncomfortably close to the 250MB unzipped limit; the ECR
# container path allows 10GB and removes the problem entirely."
FROM public.ecr.aws/lambda/python:3.12

# The migrations folder is named "migrations", not "alembic" — naming it
# "alembic" once collided with the PyPI `alembic` package's own top-level
# module at this same LAMBDA_TASK_ROOT: pip saw the directory already
# existed (from this COPY) and silently skipped installing the real
# package's files into it, leaving `from alembic import command` broken
# only inside the deployed container, never caught locally.
COPY pyproject.toml ${LAMBDA_TASK_ROOT}/pyproject.toml
COPY app ${LAMBDA_TASK_ROOT}/app
COPY migrations ${LAMBDA_TASK_ROOT}/migrations
COPY alembic.ini ${LAMBDA_TASK_ROOT}/alembic.ini

# Installing "." with --target pointed at the same directory it was copied
# into resolves and installs every runtime dependency from pyproject.toml
# alongside the app/ package already sitting there — pip builds from a
# temp location first, so this isn't circular despite source == target.
RUN pip install --no-cache-dir "${LAMBDA_TASK_ROOT}" --target "${LAMBDA_TASK_ROOT}"

# app.main:handler is the Mangum-wrapped ASGI app (app/main.py).
CMD ["app.main.handler"]
