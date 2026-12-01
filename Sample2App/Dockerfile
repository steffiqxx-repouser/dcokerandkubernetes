# Runtime image for the Sample2App Spring Boot executable JAR.
# Build the app first so that target/*.jar exists in this directory.
FROM eclipse-temurin:17-jre

WORKDIR /app

COPY target/*.jar app.jar

EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
