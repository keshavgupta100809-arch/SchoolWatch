# Build from an Android phone using GitHub Actions

1. Download and extract this ZIP on your phone.
2. In your GitHub repository, tap Add file > Upload files.
3. Upload the project files and folders from the extracted folder, preserving their paths.
4. Make sure `.github/workflows/build.yml` is included. If Android's file picker hides dot-folders,
   use GitHub's web editor to create `.github/workflows/build.yml` and paste its contents from this ZIP.
5. Commit the files to the `main` branch.
6. Open Actions, select Build SchoolWatch APK, tap Run workflow, select main, and run.
7. When successful, download the SchoolWatch-debug-apk artifact, extract it, and install the APK.

If a build fails, copy the first meaningful error from the log. Never post RTSP passwords or private
camera URLs in a public repository.
