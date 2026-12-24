// The sole executor serializes access to the private VM, SDKs and persistent caches.
properties([disableConcurrentBuilds(), buildDiscarder(logRotator(numToKeepStr: '2'))])
def tag = env.TAG_NAME
if (!tag || !(tag ==~ /4\.8-stable-vikingr\.[1-9][0-9]*/)) {
    error('This job requires a numbered Vikingr release tag')
}

def publishEditors(String tag, String commit, String group) {
    def release = group == 'desktop' ? tag : "${tag}-${group}"
    withEnv(["ENGINE_RELEASE=${release}", "ENGINE_COMMIT=${commit}", 'GH_REPO=NoxelFoxel/godot']) {
        sh 'python3 misc/vikingr/release.py manifest "$ENGINE_RELEASE" "$GH_REPO"'
        sh "mkdir -p outputs && mv dist outputs/${group}"
        archiveArtifacts artifacts: "outputs/${group}/*", fingerprint: true
        dir("outputs/${group}") {
            if (group == 'desktop') {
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
            withCredentials([string(credentialsId: 'vikingr-engine-releases', variable: 'GH_TOKEN')]) {
                sh '''#!/bin/bash
set -euo pipefail
test "$(gh api "repos/$GH_REPO/commits/$TAG_NAME" --jq .sha)" = "$ENGINE_COMMIT"
if gh release view "$ENGINE_RELEASE" --json isDraft --jq '.isDraft' | grep -qx false; then
    test "$(gh api "repos/$GH_REPO/commits/$ENGINE_RELEASE" --jq .sha)" = "$ENGINE_COMMIT"
    echo "Keeping already published release $ENGINE_RELEASE"
    exit 0
fi
options=(--verify-tag)
if [[ "$ENGINE_RELEASE" != "$TAG_NAME" ]]; then
    options=(--target "$ENGINE_COMMIT" --latest=false)
fi
gh release create "$ENGINE_RELEASE" ./* "${options[@]}" \\
    --title "Vikingr Godot $ENGINE_RELEASE" \\
    --notes "Godot 4.8 .NET with SDFGI origin offsets. Built from $ENGINE_COMMIT."
'''
            }
        }
    }
}

for (String group : ['desktop', 'osx-arm64', 'osx-x64']) {
    stage("Release ${group}") {
        catchError(buildResult: 'FAILURE', stageResult: 'FAILURE', catchInterruptions: false) {
            node('vikingr-macos') {
                timeout(time: group == 'desktop' ? 36 : 10, unit: 'HOURS') {
                    deleteDir()
                    def rev = checkout scm
                    def head = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
                    if (head != rev.GIT_COMMIT) {
                        error("Unexpected checkout for ${tag}")
                    }
                    def host = group == 'desktop' ? 'osx-arm64' : group
                    def sdk = sh(script: "bash misc/vikingr/mac-tools.sh ${host}", returnStdout: true).trim()
                    def tools = sh(script: 'echo "$HOME/.cache/vikingr-engine/tools-v1"', returnStdout: true).trim()
                    withEnv(["PATH+ENGINE=${tools}/venv/bin:${tools}/bin:${sdk}", "DOTNET_ROOT=${sdk}",
                             'VIKINGR_BUILD_JOBS=5', 'VIKINGR_CACHE_GIB=6']) {
                        sh 'python3 -B -m unittest discover -s misc/vikingr'
                        if (group == 'desktop') {
                            sh 'bash misc/vikingr/desktop.sh'
                        } else {
                            sh "python3 misc/vikingr/build.py ${group}"
                        }
                        publishEditors(tag, head, group)
                    }
                }
            }
        }
    }
}
