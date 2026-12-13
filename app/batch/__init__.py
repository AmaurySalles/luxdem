"""
Host-side orchestration of the monthly batch (#105): drives `runpodctl`, `ssh`, `rsync` and
`docker exec`, which the app container lacks. Standard library only, so it runs on the Mac
with the system Python (`python3 -m app.batch.monthly ...`).
"""
