// Loaded by the standard Jenkins Pipeline inside the M1 executor and the verified tag checkout.
def tag = env.TAG_NAME
if (!tag || !(tag ==~ /4\.8-stable-vikingr\.([6-9]|[1-9][0-9]+)/)) {
    error('This job requires a numbered Vikingr release tag')
}

def head = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
def sdk
def tools
stage('Prepare build tools') {
    sdk = sh(script: 'bash misc/vikingr/mac-tools.sh osx-arm64', returnStdout: true).trim()
    tools = sh(script: 'echo "$HOME/.cache/vikingr-engine/tools-v1"', returnStdout: true).trim()
}
withEnv(["PATH+ENGINE=${tools}/venv/bin:${tools}/bin:${sdk}", "DOTNET_ROOT=${sdk}",
         'VIKINGR_BUILD_JOBS=5', 'VIKINGR_CACHE_GIB=6']) {
    stage('Test packaging') {
        sh 'python3 -B -m unittest discover -s misc/vikingr'
    }
    stage('Build Windows and Linux') {
        timeout(time: 36, unit: 'HOURS') {
            dir('dist') { deleteDir() }
            sh 'bash misc/vikingr/desktop.sh'
            archiveArtifacts artifacts: 'dist/*.zip', fingerprint: true
        }
    }
    stage('Build Apple Silicon') {
        timeout(time: 10, unit: 'HOURS') {
            sh 'python3 misc/vikingr/build.py osx-arm64'
            archiveArtifacts artifacts: 'dist/osx-arm64.zip', fingerprint: true
        }
    }
    stage('Verify release') {
        sh 'python3 misc/vikingr/release.py manifest "$TAG_NAME" NoxelFoxel/godot'
        archiveArtifacts artifacts: 'dist/engine.json,dist/SHA512SUMS', fingerprint: true
    }
    stage('Publish release') {
        withEnv(["ENGINE_COMMIT=${head}", 'GH_REPO=NoxelFoxel/godot']) {
            withCredentials([string(credentialsId: 'godot-custom', variable: 'GH_TOKEN')]) {
                sh '''#!/bin/bash
set -euo pipefail
test "$(gh api "repos/$GH_REPO/commits/$TAG_NAME" --jq .sha)" = "$ENGINE_COMMIT"
gh release create "$TAG_NAME" --verify-tag dist/*.zip dist/engine.json dist/SHA512SUMS \\
    --title "Vikingr Godot $TAG_NAME" \\
    --notes "Godot 4.8 .NET with SDFGI origin offsets. Built from $ENGINE_COMMIT."
'''
            }
        }
        dir('dist') {
            sh '''#!/bin/bash
set -euo pipefail
root="$HOME/.cache/vikingr-engine/releases"
mkdir -p "$root"
if [[ ! -d "$root/$TAG_NAME" ]]; then
    tmp="$(mktemp -d "$root/release.XXXXXX")"
    cp templates.zip engine.json "$tmp/"
    mv "$tmp" "$root/$TAG_NAME"
fi
'''
        }
    }
}
return this
