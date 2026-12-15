FROM golang:1.23-alpine AS build
WORKDIR /src
COPY go.mod ./
RUN go mod download
COPY *.go ./
RUN go mod tidy && CGO_ENABLED=0 go build -trimpath -o /task-api .
FROM alpine:3.21
RUN addgroup -S app && adduser -S app -G app && mkdir -p /media && chown app:app /media
ENV MEDIA_DIR=/media
COPY --from=build /task-api /usr/local/bin/task-api
USER app
EXPOSE 8080
CMD ["/usr/local/bin/task-api"]
