"""Entry point for selecting and running DATE 2027 experiments."""


def run_date_experiments():
    """Import DATE 2027 experiment functions and expose their run commands.

    Experiments are disabled by default; uncomment the desired calls in the
    ISCAS85, adder optimization, or concurrent SET test sections before running.

    Returns:
        None.
    """

    ############################################
    # DATE 2027 ISCAS85 Experiments            #
    ############################################

    from DATE2027.ISCAS85.InputTests.iscas_input_sweep import (
        run_c17,
        run_c432,
        run_c499,
        run_c880,
        run_c1355,
        run_c1908,
        run_c3540,
    )
    from DATE2027.ISCAS85.InputTests.iscas_input_sweep import (
        run_c499_v2,
        run_c880_v2,
        run_c1355_v2,
        run_c1908_v2,
    )

    ## Uncomment to run the DATE 2027 ISCAS85 experiments
    ## It is adviced to run these one at a time

    # run_c17()
    # run_c432()
    # run_c499()
    # run_c499_v2()
    # run_c880()
    # run_c880_v2()
    # run_c1355()
    # run_c1355_v2()
    # run_c1908()
    # run_c1908_v2()
    # run_c3540()

    ############################################
    # DATE 2027 ISCAS85 Variance Experiments   #
    ############################################

    from DATE2027.ISCAS85.ModelVariance.iscas_parameter_sweep import run_c17_variance, run_c432_variance
    
    ## Uncomment to run the DATE 2027 ISCAS85 Device Variance experiments
    ## It is adviced to run these one at a time

    # run_c17_variance()
    # run_c432_variance()
    
    ############################################
    # DATE 2027 Adder Optimisation Experiments #
    ############################################

    from DATE2027.Adder.adder import (
        optimise_rohani_ccece_energy,
        optimise_rohani_ccece_quality,
        optimise_seiler_ccmcc_energy,
        optimise_seiler_ccmcc_quality,
        optimise_seiler_lascas_energy,
        optimise_seiler_lascas_quality,
        optimise_simpler_adder_energy,
        optimise_simpler_adder_quality,
        optimise_kaushik_jetcas_energy,
        optimise_kaushik_jetcas_quality,
        optimise_talati_tnano_v2_energy,
        optimise_talati_tnano_v2_quality,
        optimise_felix_adder_energy,
        optimise_felix_adder_quality,
        test_adder,
    )

    ## Uncomment to run the DATE 2027 Adder experiments
    ## It is adviced to run these one at a time

    # # Test runs
    # test_adder()

    # # Energy optimisation runs
    # optimise_rohani_ccece_energy()
    # optimise_seiler_ccmcc_energy()
    # optimise_seiler_lascas_energy()
    # optimise_simpler_adder_energy()
    # optimise_kaushik_jetcas_energy()
    # optimise_talati_tnano_v2_energy()
    # optimise_felix_adder_energy()

    # # Quality optimisation runs
    # optimise_rohani_ccece_quality()
    # optimise_seiler_ccmcc_quality()
    # optimise_seiler_lascas_quality()
    # optimise_simpler_adder_quality()
    # optimise_kaushik_jetcas_quality()
    # optimise_talati_tnano_v2_quality()
    # optimise_felix_adder_quality()
    
    ############################################
    # DATE 2027 Concurrent SET Tests           #
    ############################################
    
    from DATE2027.SETTEST.settests import create_set_algorithms, run_settests, plot_results
    
    ## Uncomment to run the DATE 2027 SETTEST experiments
    
    # create_set_algorithms()
    # run_settests()
    # plot_results()

    pass


if __name__ == "__main__":
    run_date_experiments()
