# Definitional proc to organize widgets for parameters.
proc init_gui { IPINST } {
  ipgui::add_param $IPINST -name "Component_Name"
  #Adding Page
  set Page_0 [ipgui::add_page $IPINST -name "Page 0"]
  ipgui::add_param $IPINST -name "T3_NUM_BRAM" -parent ${Page_0}
  ipgui::add_param $IPINST -name "TROJAN_FORCE_EN" -parent ${Page_0}
  ipgui::add_param $IPINST -name "TROJAN_INCLUDE" -parent ${Page_0}


}

proc update_PARAM_VALUE.T3_NUM_BRAM { PARAM_VALUE.T3_NUM_BRAM } {
	# Procedure called to update T3_NUM_BRAM when any of the dependent parameters in the arguments change
}

proc validate_PARAM_VALUE.T3_NUM_BRAM { PARAM_VALUE.T3_NUM_BRAM } {
	# Procedure called to validate T3_NUM_BRAM
	return true
}

proc update_PARAM_VALUE.TROJAN_FORCE_EN { PARAM_VALUE.TROJAN_FORCE_EN } {
	# Procedure called to update TROJAN_FORCE_EN when any of the dependent parameters in the arguments change
}

proc validate_PARAM_VALUE.TROJAN_FORCE_EN { PARAM_VALUE.TROJAN_FORCE_EN } {
	# Procedure called to validate TROJAN_FORCE_EN
	return true
}

proc update_PARAM_VALUE.TROJAN_INCLUDE { PARAM_VALUE.TROJAN_INCLUDE } {
	# Procedure called to update TROJAN_INCLUDE when any of the dependent parameters in the arguments change
}

proc validate_PARAM_VALUE.TROJAN_INCLUDE { PARAM_VALUE.TROJAN_INCLUDE } {
	# Procedure called to validate TROJAN_INCLUDE
	return true
}


proc update_MODELPARAM_VALUE.TROJAN_INCLUDE { MODELPARAM_VALUE.TROJAN_INCLUDE PARAM_VALUE.TROJAN_INCLUDE } {
	# Procedure called to set VHDL generic/Verilog parameter value(s) based on TCL parameter value
	set_property value [get_property value ${PARAM_VALUE.TROJAN_INCLUDE}] ${MODELPARAM_VALUE.TROJAN_INCLUDE}
}

proc update_MODELPARAM_VALUE.TROJAN_FORCE_EN { MODELPARAM_VALUE.TROJAN_FORCE_EN PARAM_VALUE.TROJAN_FORCE_EN } {
	# Procedure called to set VHDL generic/Verilog parameter value(s) based on TCL parameter value
	set_property value [get_property value ${PARAM_VALUE.TROJAN_FORCE_EN}] ${MODELPARAM_VALUE.TROJAN_FORCE_EN}
}

proc update_MODELPARAM_VALUE.T3_NUM_BRAM { MODELPARAM_VALUE.T3_NUM_BRAM PARAM_VALUE.T3_NUM_BRAM } {
	# Procedure called to set VHDL generic/Verilog parameter value(s) based on TCL parameter value
	set_property value [get_property value ${PARAM_VALUE.T3_NUM_BRAM}] ${MODELPARAM_VALUE.T3_NUM_BRAM}
}

