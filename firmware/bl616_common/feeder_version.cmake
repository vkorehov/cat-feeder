# Included by both BL616 firmwares' CMakeLists.txt after setting FEEDER_IMAGE (its name: setup or main, SOFTWARE.md
# "Names"): feeder_version.h with FEEDER_IMAGE and FEEDER_VERSION, regenerated before every build
# (version_gen.cmake); a define set at configure time went stale, the incremental build never reconfigures (host.mk).
set(FEEDER_GEN ${CMAKE_CURRENT_BINARY_DIR}/feeder_gen)
add_custom_target(feeder_version
                  COMMAND ${CMAKE_COMMAND} -DROOT=${CMAKE_CURRENT_LIST_DIR}/../.. -DIMAGE=${FEEDER_IMAGE}
                          -DOUT=${FEEDER_GEN}/feeder_version.h -P ${CMAKE_CURRENT_LIST_DIR}/version_gen.cmake
                  BYPRODUCTS ${FEEDER_GEN}/feeder_version.h)
add_dependencies(app feeder_version)
target_include_directories(app PRIVATE ${FEEDER_GEN})
