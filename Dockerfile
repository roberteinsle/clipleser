# Python version: also in pyproject.toml (requires-python) and .github/workflows/build.yml
ARG PYTHON_VERSION=3.13

FROM python:${PYTHON_VERSION}-slim AS build
WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy
RUN pip install --no-cache-dir uv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
# yt-dlp gets its own environment: only this one may change at runtime.
RUN UV_PROJECT_ENVIRONMENT=/opt/yt-dlp uv sync --locked --only-group downloader
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

FROM python:${PYTHON_VERSION}-slim
# pip is not needed at runtime, and the libraries bundled with it show up in the image scan.
RUN apt-get update \
    && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/* \
    && pip uninstall -y --root-user-action=ignore pip \
    && useradd --create-home --uid 1000 app \
    && install -d -o app -g app /data
COPY --from=build /usr/local/bin/uv /usr/local/bin/uv
COPY --from=build /app/.venv /app/.venv
COPY --from=build --chown=app:app /opt/yt-dlp /opt/yt-dlp
COPY docker/entrypoint.sh /usr/local/bin/entrypoint
ARG GIT_SHA=unknown
RUN echo "${GIT_SHA}" > /app/VERSION_HASH
ENV PATH="/app/.venv/bin:/opt/yt-dlp/bin:$PATH" PYTHONUNBUFFERED=1 DATA_DIR=/data
USER app
VOLUME /data
EXPOSE 8080
ENTRYPOINT ["entrypoint"]
# One process only: sign-ins and running jobs live in memory.
CMD ["uvicorn", "--factory", "clipleser.app:create_app", "--host", "0.0.0.0", "--port", "8080", "--no-access-log"]
