include $(TOPDIR)/rules.mk

PKG_NAME:=luci-app-tvguard
PKG_VERSION:=0.1.16
PKG_RELEASE:=28
PKG_LICENSE:=MIT
PKG_MAINTAINER:=TV Guard contributors

# package.mk is required: luci.mk ignores our former custom prepare hook
# and can override the lifecycle hooks necessary for the integrated Bridge.
include $(INCLUDE_DIR)/package.mk

define Package/luci-app-tvguard
  SECTION:=luci
  CATEGORY:=LuCI
  SUBMENU:=3. Applications
  TITLE:=TV Guard - 家庭电视时间管理
  DEPENDS:=+luci-base +rpcd +curl +uhttpd +jsonfilter
  PKGARCH:=x86_64
  CONFLICTS:=tvguard-agent-bridge
  PROVIDES:=tvguard-agent-bridge
endef

define Package/luci-app-tvguard/description
  LuCI UI, policy daemon, parent remote, and integrated TV Agent Bridge
  for x86_64 OpenWrt routers (fw3 or fw4 candidate).
endef

define Build/Prepare
	$(INSTALL_DIR) $(PKG_BUILD_DIR)/root $(PKG_BUILD_DIR)/htdocs
	$(CP) ./root/. $(PKG_BUILD_DIR)/root/
	$(CP) ./htdocs/. $(PKG_BUILD_DIR)/htdocs/
	sh ./scripts/stage-openwrt-native.sh "$(CURDIR)" "$(PKG_BUILD_DIR)"
endef

define Build/Configure
endef

define Build/Compile
endef

define Package/luci-app-tvguard/install
	$(INSTALL_DIR) $(1)/www
	$(CP) $(PKG_BUILD_DIR)/root/. $(1)/
	$(CP) $(PKG_BUILD_DIR)/htdocs/. $(1)/www/
	# Rootfs image installs skip runtime postinst; pre-enable the late one-shot
	# bootstrap so it is present when rcS enumerates its S* links at boot.
	$(INSTALL_DIR) $(1)/etc/rc.d
	ln -snf ../init.d/tvguard-native-bootstrap $(1)/etc/rc.d/S94tvguard-native-bootstrap
endef

# One source of truth: exactly the same opkg scripts as scripts/build-ipk.sh.
# GNU make's file-read function retains the original shell syntax and newlines.
define Package/luci-app-tvguard/conffiles
$(file <$(CURDIR)/ipkg/conffiles)
endef

define Package/luci-app-tvguard/preinst
$(file <$(CURDIR)/ipkg/preinst)
endef

define Package/luci-app-tvguard/postinst
$(file <$(CURDIR)/ipkg/postinst)
endef

define Package/luci-app-tvguard/prerm
$(file <$(CURDIR)/ipkg/prerm)
endef

$(eval $(call BuildPackage,luci-app-tvguard))
