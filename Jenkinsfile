// Trusted release tags only. No PR builds or controller executor required.
properties([disableConcurrentBuilds(), buildDiscarder(logRotator(numToKeepStr: '5'))])
def tag = env.TAG_NAME
if (!tag || !(tag ==~ /4\.8-stable-vikingr\.[1-9][0-9]*/)) {
    error('This job requires a numbered Vikingr release tag')
}

def agentLabel(String rid) {
    def key = 'VIKINGR_' + rid.toUpperCase().replace('-', '_') + '_LABEL'
    return env."${key}" ?: (rid.startsWith('osx-') ? 'vikingr-macos' : "vikingr-${rid}")
}

def checkoutTag(String tag) {
    def rev = checkout scm
    dir('dist') { deleteDir() }
    def head = isUnix() ? sh(script: 'git rev-parse HEAD', returnStdout: true).trim() :
                          bat(script: '@git rev-parse HEAD', returnStdout: true).trim()
    if (head != rev.GIT_COMMIT) {
        error("Unexpected checkout for ${tag}")
    }
    return head
}

def compileEditor(String rid) {
    withEnv(["ENGINE_RID=${rid}"]) {
        if (isUnix()) {
            sh 'python3 misc/vikingr/build.py "$ENGINE_RID"'
        } else {
            bat 'python misc/vikingr/build.py "%ENGINE_RID%"'
        }
    }
}

def publishEditors(String tag, String commit, String mac) {
    def release = mac ? "${tag}-${mac}" : tag
    withEnv(["ENGINE_RELEASE=${release}", "ENGINE_COMMIT=${commit}", 'GH_REPO=NoxelFoxel/godot']) {
        sh 'python3 misc/vikingr/release.py manifest "$ENGINE_RELEASE" "$GH_REPO"'
        archiveArtifacts artifacts: 'dist/*', fingerprint: true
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
gh release create "$ENGINE_RELEASE" dist/* "${options[@]}" \\
    --title "Vikingr Godot $ENGINE_RELEASE" \\
    --notes "Godot 4.8 .NET editors with SDFGI origin offsets. Built from $ENGINE_COMMIT."
'''
        }
    }
}

def desktopBuild(String tag, String rid) {
    return {
        stage("Build ${rid}") {
            node(agentLabel(rid)) {
                def head = checkoutTag(tag)
                compileEditor(rid)
                writeFile file: "revision-${rid}", text: head
                stash name: rid, includes: "dist/${rid}.zip,revision-${rid}"
            }
        }
    }
}

def macBuild(String tag, String rid) {
    return {
        timeout(time: 8, unit: 'HOURS') {
            stage("Release ${rid}") {
                node(agentLabel(rid)) {
                    def head = checkoutTag(tag)
                    compileEditor(rid)
                    publishEditors(tag, head, rid)
                }
            }
        }
    }
}

def desktop = ['linux-x64', 'linux-arm64', 'win-x64']
parallel(
    desktop: {
        timeout(time: 6, unit: 'HOURS') {
            def builds = [:]
            for (String rid : desktop) {
                builds[rid] = desktopBuild(tag, rid)
            }
            parallel builds
            stage('Publish Windows and Linux') {
                node(agentLabel('linux-x64')) {
                    def head = checkoutTag(tag)
                    for (String rid : desktop) {
                        unstash rid
                        if (readFile("revision-${rid}") != head) {
                            error("Mismatched commit for ${rid}")
                        }
                    }
                    publishEditors(tag, head, '')
                }
            }
        }
    },
    intelMac: macBuild(tag, 'osx-x64'),
    appleSilicon: macBuild(tag, 'osx-arm64'),
    failFast: false
)
