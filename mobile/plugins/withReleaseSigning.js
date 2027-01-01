/**
 * Signs release builds with Qlutch's own key when this computer has it, and with Android's
 * debug key otherwise (fine for testing, refused by Google Play).
 *
 * The key is described in ~/.gradle/gradle.properties, never in this repository:
 *
 *     QLUTCH_KEYSTORE=/Users/you/keys/qlutch-upload.jks
 *     QLUTCH_KEYSTORE_PASSWORD=…
 *     QLUTCH_KEY_ALIAS=qlutch
 *     QLUTCH_KEY_PASSWORD=…
 */
const { withAppBuildGradle } = require("expo/config-plugins");

const DEBUG_CONFIG = "    signingConfigs {\n";
const RELEASE = /(release \{[^}]*?)signingConfig signingConfigs\.debug/;

const RELEASE_CONFIG = `${DEBUG_CONFIG}        release {
            if (project.hasProperty('QLUTCH_KEYSTORE')) {
                storeFile file(QLUTCH_KEYSTORE)
                storePassword QLUTCH_KEYSTORE_PASSWORD
                keyAlias QLUTCH_KEY_ALIAS
                keyPassword QLUTCH_KEY_PASSWORD
            }
        }
`;

// Google Play only takes the bundle, so a bundle with the debug key is always a mistake.
const GUARD = `
gradle.taskGraph.whenReady { graph ->
    if (graph.hasTask(':app:bundleRelease') && !project.hasProperty('QLUTCH_KEYSTORE')) {
        throw new GradleException('No QLUTCH_KEYSTORE in ~/.gradle/gradle.properties: see docs/PLAY-STORE.md')
    }
}
`;

module.exports = (config) =>
  withAppBuildGradle(config, (gradle) => {
    let { contents } = gradle.modResults;
    if (contents.includes("QLUTCH_KEYSTORE")) return gradle;
    if (!contents.includes(DEBUG_CONFIG) || !RELEASE.test(contents)) {
      throw new Error("withReleaseSigning: build.gradle isn't laid out as expected.");
    }
    contents = contents.replace(DEBUG_CONFIG, RELEASE_CONFIG);
    contents = contents.replace(
      RELEASE,
      "$1signingConfig project.hasProperty('QLUTCH_KEYSTORE') ? signingConfigs.release : signingConfigs.debug",
    );
    gradle.modResults.contents = contents + GUARD;
    return gradle;
  });
