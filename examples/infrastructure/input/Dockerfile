FROM python:3.12-slim AS base
WORKDIR /app
FROM base AS runtime
EXPOSE 9000
ENTRYPOINT ["python"]
CMD ["worker.py"]
