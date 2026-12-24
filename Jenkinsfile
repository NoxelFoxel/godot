// Standard Pipeline job. Builds are explicit to prevent recompiling a promoted release.
properties([disableConcurrentBuilds(), parameters([
    string(name: 'ENGINE_TAG', defaultValue: '', description: 'New Vikingr tag after 4.8-stable-vikingr.5')
])])
def tag = params.ENGINE_TAG?.trim()
if (!(tag ==~ /4[.]8-stable-vikingr[.]([6-9]|[1-9][0-9]+)/)) {
    error('Use a new numbered release tag after .5')
}
node('vikingr-macos') {
    stage('Checkout release tag') {
        deleteDir()
        checkout([$class: 'GitSCM', branches: [[name: 'refs/tags/' + tag]],
            userRemoteConfigs: [[url: 'https://github.com/NoxelFoxel/godot.git',
                refspec: '+refs/tags/' + tag + ':refs/tags/' + tag]],
            extensions: [[$class: 'CloneOption', shallow: true, depth: 1, honorRefspec: true, timeout: 40]]])
    }
    withEnv(['TAG_NAME=' + tag]) { load 'misc/vikingr/jenkins.groovy' }
}
