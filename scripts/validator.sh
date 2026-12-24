#!/bin/sh
# Builds Steinberg's validator into .cache/validator. The SDK is only used for this: the framework
# itself contains none of it.
set -eu
commit=3cdf9ca5d1f5b1b21e0a86832aa4abe55607bd96

if [ ! -d "$VST3_SDK/.git" ]; then
    git init -q "$VST3_SDK"
    git -C "$VST3_SDK" remote add origin https://github.com/steinbergmedia/vst3sdk.git
fi
git -C "$VST3_SDK" fetch -q --depth 1 origin "$commit"
git -C "$VST3_SDK" checkout -q FETCH_HEAD
git -C "$VST3_SDK" submodule update -q --init --depth 1 base cmake pluginterfaces public.sdk

# The other host samples want gtkmm and JACK. The validator only reads a header of theirs, so they
# stay but aren't built.
git -C "$VST3_SDK/public.sdk" checkout -q -- samples/vst-hosting
for sample in audiohost editorhost inspectorapp; do
    rm -f "$VST3_SDK/public.sdk/samples/vst-hosting/$sample/CMakeLists.txt"
done

build=${VALIDATOR%/bin/*}
cmake -G Ninja -S "$VST3_SDK" -B "$build" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_C_COMPILER=/usr/bin/gcc -DCMAKE_CXX_COMPILER=/usr/bin/g++ \
    -DSMTG_ENABLE_VSTGUI_SUPPORT=OFF -DSMTG_ENABLE_VST3_PLUGIN_EXAMPLES=OFF \
    -DSMTG_ENABLE_VST3_HOSTING_EXAMPLES=ON
nice ninja -j3 -C "$build" validator
test -x "$VALIDATOR"
