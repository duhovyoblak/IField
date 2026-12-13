#==============================================================================
# Siqo class ISeries
#------------------------------------------------------------------------------
import cmath

from   .                      import logger
from   .idata                 import InfoData

#==============================================================================
# Module's constants
#------------------------------------------------------------------------------
_VER   = '1.3.0'

_IPTYPE_SERIES = 'ipSeries'

_AXES  = {'i': 'Time tick'}            # Default axes
_VALS  = {'s': {'name': 'State', 'color': '#1f77b4'},
          'd': {'name': 'Delta', 'color': '#ff7f0e'},
          'f': {'name': 'Force', 'color': '#2ca02c'}}  # Default values

#==============================================================================
# Module's variables
#------------------------------------------------------------------------------
InfoData.setSchema(_IPTYPE_SERIES, {'axes': _AXES, 'vals': _VALS})

#==============================================================================
# ISeries
#------------------------------------------------------------------------------
class ISeries(InfoData):

    #==========================================================================
    # Static variables & methods
    #--------------------------------------------------------------------------

    #==========================================================================
    # Constructor & utilities
    #--------------------------------------------------------------------------
    def __init__(self, name, dTime=1):
        """Calls constructor of ISeries, e.g. one-dimensional InfoData
        Parameters:
        - name   : Name of the ISeries object
        - dTime  : Time step between consecutive points in seconds
        """

        #----------------------------------------------------------------------
        # Super constructor
        #----------------------------------------------------------------------
        super().__init__(name)
        self.setIpType(_IPTYPE_SERIES)

        #----------------------------------------------------------------------
        # ISeries specific parameters
        #----------------------------------------------------------------------
        self.param['dTime'] = {'label': 'Časový krok', 'value': dTime, 'type': 'float'}  # Time step between consecutive points in seconds

        #----------------------------------------------------------------------
        # Private datove polozky triedy
        #----------------------------------------------------------------------
        self.markov = None    # InfoData markov model for the series



        #----------------------------------------------------------------------
        logger.info(f"{self.param['name']['value']}.constructor: done")

    #--------------------------------------------------------------------------
    def getCreateParams(self)->list:
        """Returns list of params to be asked from the user during create dialogue.
        """

        return ['cnts', 'dTime']

    #--------------------------------------------------------------------------
    def useCreateParams(self):
        """Use the class-specific parameters obtained during the creation of the InfoData.
        """

        #----------------------------------------------------------------------
        # Pouzijem value z parametrov create dialogu
        #----------------------------------------------------------------------
        self.param['dTime']['value'] = float(self.param['dTime']['value'])

    #==========================================================================
    # Dynamics methods for ISeries
    #--------------------------------------------------------------------------
    def mapSetMethods(self) -> dict:
        "Returns map of methods setting keyed value to function value for respective parameters"

        #----------------------------------------------------------------------
        # Get methods from super class
        #----------------------------------------------------------------------
        methods = super().mapSetMethods()

        #---------------------------------------------------------------------
        # Add ISeries specific methods
        #----------------------------------------------------------------------
        methods['ISeries deltas'      ] = {'dataMethod' :self.deltas
                                          ,'visible'    :True
                                          ,'pointMethod':None
                                          ,'params'     :{}
                                          ,'paramAsk'   :True
                                          ,'outData'    :None
                                          ,'outKey'     :'d'
                                          }

        methods['ISeries deltaInverse'] = {'dataMethod' :self.deltaInverse
                                          ,'visible'    :True
                                          ,'pointMethod':None
                                          ,'params'     :{}
                                          ,'paramAsk'   :True
                                          ,'outData'    :None
                                          ,'outKey'     :'s'
                                          }

        methods['ISeries autoSimilarMarkov'] = {'dataMethod' :self.autoSimilarMarkov
                                          ,'visible'    :True
                                          ,'pointMethod':None
                                          ,'params'     :{'dim': 3, 'forceMin': 0.8}
                                          ,'paramAsk'   :True
                                          ,'outData'    :None
                                          ,'outKey'     :'f'
                                          }

        methods['ISeries autocorr'    ] = {'dataMethod' :self.autoCorr
                                          ,'visible'    :True
                                          ,'pointMethod':None
                                          ,'params'     :{'maxTau': 32}
                                          ,'paramAsk'   :True
                                          ,'outData'    :'IFtion'
                                          ,'outKey'     :'ac'
                                          }

        methods['AutoPhaseCorrelation'] = {'dataMethod' :self.APC
                                          ,'visible'    :True
                                          ,'pointMethod':None
                                          ,'params'     :{'maxTau': 32}
                                          ,'paramAsk'   :True
                                          ,'outData'    :'IFtion'
                                          ,'outKey'     :'apc'
                                          }

        #---------------------------------------------------------------------
        return methods

    #==========================================================================
    # Line methods to apply in Dynamics methods
    #--------------------------------------------------------------------------
    def deltas(self, inKey:str, outKey:str, params:dict, outData:'InfoData') -> int|None:
        """Compute deltas of states between consecutive points.
        - inKey  : Key of the value to be read by the method
        - outKey : Key of the value to be set by the method
        - params : Parameters for the method as dict
        - outData: InfoData to store output data
        Returns count of updated InfoPoints or None if initialization failed due to incompatible parameters or undefined ipType.
        """

        logger.info(f"{self.param['name']['value']}.deltas: {outData.param['name']['value']}[{outKey}] = <Deltas>({inKey}) with params {params}")
        pts = 0

        #----------------------------------------------------------------------
        # Skontrolujem vstupne udaje
        #----------------------------------------------------------------------
        if len(self.actList) < 2:
            logger.warning(f"{self.param['name']['value']}.deltas: Not enough InfoPoints to compute deltas")
            return None

        #----------------------------------------------------------------------
        # Inicializujem vystupny objekt outData
        #----------------------------------------------------------------------

        #----------------------------------------------------------------------
        # Ziskam pracovny zoznam InfoPoints na aplikovanie metody (subData)
        #----------------------------------------------------------------------
        points = self.actList
        prevS  = 0

        #----------------------------------------------------------------------
        # Prejdem vsetky body v subdata a pre kazdy bod nastavim hodnotu ako rozdiel medzi hodnotou bodu a predosleho bodu
        #----------------------------------------------------------------------
        for i in range(len(points)):

            point = points[i]
            currS = point.val(valKey=inKey)

            #------------------------------------------------------------------
            # Vypocet a nastavenie delty
            #------------------------------------------------------------------
            try:
                delta = currS - prevS
                outData.pointByPos(i).setVal(outKey, delta)

            except Exception as e:
                logger.error(f"{self.param['name']['value']}.deltas: For point {i}, currS={currS}, prevS={prevS}: {e}")
                return None

            #------------------------------------------------------------------
            # Posun na nasledujuci bod
            #------------------------------------------------------------------
            prevS = currS
            pts  += 1

        #----------------------------------------------------------------------
        logger.info(f"{self.param['name']['value']}.deltas: {pts} InfoPoints was updated for key '{outKey}' in deltas")

    #--------------------------------------------------------------------------
    def deltaInverse(self, inKey:str, outKey:str, params:dict, outData:'InfoData') -> int|None:
        """Re-create states from deltas between consecutive points.
        - inKey  : Key of the value to be read by the method
        - outKey : Key of the value to be set by the method
        - params : Parameters for the method as dict
        - outData: InfoData to store output data
        Returns count of updated InfoPoints or None if initialization failed due to incompatible parameters or undefined ipType.
        """

        logger.info(f"{self.param['name']['value']}.deltaInverse: {outData.param['name']['value']}[{outKey}] = <DeltaInverse>({inKey}) with params {params}")
        pts = 0

        #----------------------------------------------------------------------
        # Skontrolujem vstupne udaje
        #----------------------------------------------------------------------
        if len(self.actList) < 2:
            logger.warning(f"{self.param['name']['value']}.deltaInverse: Not enough InfoPoints to compute delta inverse")
            return None

        #----------------------------------------------------------------------
        # Inicializujem vystupny objekt outData
        #----------------------------------------------------------------------

        #----------------------------------------------------------------------
        # Ziskam pracovny zoznam InfoPoints na aplikovanie metody (subData)
        #----------------------------------------------------------------------
        points = self.actList
        prevS  = 0

        #----------------------------------------------------------------------
        # Prejdem vsetky body v subdata a pre kazdy bod nastavim hodnotu ako rozdiel medzi hodnotou bodu a predosleho bodu
        #----------------------------------------------------------------------
        for i in range(len(points)):

            point = points[i]
            delta = point.val(valKey=inKey)

            #------------------------------------------------------------------
            # Vypocet a nastavenie state
            #------------------------------------------------------------------
            try:
                currS = prevS + delta
                outData.pointByPos(i).setVal(outKey, currS)

            except Exception as e:
                logger.error(f"{self.param['name']['value']}.deltaInverse: For point {i}, currS={currS}, prevS={prevS}: {e}")
                return None

            #------------------------------------------------------------------
            # Posun na nasledujuci bod
            #------------------------------------------------------------------
            prevS = currS
            pts  += 1

        #----------------------------------------------------------------------
        logger.info(f"{self.param['name']['value']}.deltaInverse: {pts} states was re-created for key '{outKey}'")

    #--------------------------------------------------------------------------
    def autoSimilarMarkov(self, inKey:str, outKey:str, params:dict, outData:'InfoData') -> int|None:
        """Compute Markov transitions of states between consecutive points.
        - inKey  : Key of the state to be read by the internal Markov model
        - outKey : Key for the force to be set using the Markov model
        - params : Parameters for the method as dict
        - outData: InfoData to store output data
        Returns count of updated InfoPoints or None if initialization failed due to incompatible parameters or undefined ipType.
        """

        logger.info(f"{self.param['name']['value']}.autoSimilarMarkov: {outData.param['name']['value']}[{outKey}] = <Markov>({inKey}) with params {params}")

        #----------------------------------------------------------------------
        # Skontrolujem vstupne udaje
        #----------------------------------------------------------------------
        if len(self.actList) < 2:
            logger.warning(f"{self.param['name']['value']}.autoSimilarMarkov: Not enough InfoPoints to proceed")
            return None

        if 'dim' not in params:
            logger.warning(f"{self.param['name']['value']}.autoSimilarMarkov: Missing 'dim' parameter")
            return None

        dim = params.get('dim', 1)

        #----------------------------------------------------------------------
        # Pripravim interny markovov model ak neexistuje
        #----------------------------------------------------------------------
        if self.markov is None or self.markov.getDim() != dim:

            self.markov = InfoData.new(name=f'Markov({self.valNameByKey(inKey)})', iDataType='IMarkov')
            self.markov.setDim(dim)

        #----------------------------------------------------------------------
        # Ziskam pracovny zoznam InfoPoints na aplikovanie metody (subData)
        #----------------------------------------------------------------------
        points = self.actList

        #----------------------------------------------------------------------
        # Prejdem vsetky body v subdata a poslem do markovovskeho analyzatora hodnotu state
        #----------------------------------------------------------------------
        pts = 0
        for point in points:

            state = point.val(valKey=inKey)

            #------------------------------------------------------------------
            # Pozorovanie state
            #------------------------------------------------------------------
            if self.markov.observe(state):
                pts += 1

            else:
                logger.error(f"{self.param['name']['value']}.autoSimilarMarkov: Failed to observe state '{state}' for key '{outKey}', observation cancelled.")
                return None

        logger.info(f"{self.param['name']['value']}.autoSimilarMarkov: {pts} InfoPoints was observed in Markov")

        #----------------------------------------------------------------------
        # Prejdem vsetky body v subdata a poslem do markovovskeho analyzatora hodnotu state
        # Zapamatam si hodnotu force pre kazdy point, kladne force do forPos, zaporne do forNeg
        #----------------------------------------------------------------------
        idx = 0
        forPos = []
        forNeg = []

        for point in points:

            state = point.val(valKey=inKey)

            #------------------------------------------------------------------
            # Ziskanie pravdepodobnosti a force pre point pomocou evaluate state
            #------------------------------------------------------------------
            resp = self.markov.evaluate(state)

            if resp is not None:

                force = resp['for']
                point.setVal('f', force)

                if   force >= 0: forPos.append((force, idx))
                elif force <  0: forNeg.append((force, idx))

                idx += 1

            else:
                logger.error(f"{self.param['name']['value']}.autoSimilarMarkov: Failed to get probs and force for state '{state}' for key '{outKey}', observation cancelled.")
                return None

        logger.info(f"{self.param['name']['value']}.autoSimilarMarkov: {pts} InfoPoints was evaluated in Markov analyzer")

        #----------------------------------------------------------------------
        # Zotriedim body podla hodnoty force, kladne a zaporne oddelene
        #----------------------------------------------------------------------
        forPos.sort(reverse=True)
        forNeg.sort()

        forceMin = params['forceMin']
        mods = 0

        #----------------------------------------------------------------------
        # Synchronne citam polozky z forPos a forNeg az kym forcePos - forceNeg neklesne pod parameter 'forceMin'
        #----------------------------------------------------------------------

        for posItem, negItem in zip(forPos, forNeg):

            forcePos, idxPos = posItem
            forceNeg, idxNeg = negItem

            #------------------------------------------------------------------
            # Ak celkova force klesne pod forceMin, ukoncim spracovanie
            #------------------------------------------------------------------
            if (-forceNeg < forceMin) or (forcePos < forceMin):
                break

            #------------------------------------------------------------------
            # Presuniem hodnotu 1 zo state z pointu forceNeg do pointu forcePos
            #------------------------------------------------------------------
            statePos = self.actList[idxPos].val(valKey=inKey)
            self.actList[idxPos].setVal(inKey, statePos+1)

            stateNeg = self.actList[idxNeg].val(valKey=inKey)
            self.actList[idxNeg].setVal(inKey, stateNeg-1)
            mods += 1

        #----------------------------------------------------------------------
        logger.info(f"{self.param['name']['value']}.autoSimilarMarkov: state of {mods} InfoPoints was updated for key '{inKey}'")
        return mods

    #--------------------------------------------------------------------------
    def autoCorr(self, inKey:str, outKey:str, params:dict, outData:'InfoData') -> int|None:
        """Compute auto-correlation of states.
        - inKey  : Key of the value to be read by the method
        - outKey : Key of the value to be set by the method
        - params : Parameters for the method as dict
        - outData: InfoData to store output data
        Returns count of updated InfoPoints or None if initialization failed due to incompatible parameters or undefined ipType.
        """

        logger.info(f"{self.param['name']['value']}.autoCorr: {outData.param['name']['value']}[{outKey}] = <AutoCorr>({inKey}) with params {params}")

        #----------------------------------------------------------------------
        # Pripravim vystupny objekt outData
        #----------------------------------------------------------------------
        maxTau = params.get('maxTau', 32)

        outData.setSchemaAxe( key='x' , name='Tau time')
        outData.setSchemaVal( key='ac', name=f'AC({self.valNameByKey(inKey)})' )
        outData.init( cnts=(maxTau+1,) )

        #----------------------------------------------------------------------
        # Ziskam pracovny zoznam InfoPoints na aplikovanie metody (subData)
        #----------------------------------------------------------------------
        inPoints = self.actList
        n = len(inPoints)

        #----------------------------------------------------------------------
        # Prejdem tau od 0 po N-1, kde N je pocet bodov v subdata
        #----------------------------------------------------------------------
        for tau in range(maxTau+1):

            suma = 0
            prod = 0

            #------------------------------------------------------------------
            # Prejdem dvojice bodov (i, i+tau) a pre kazdu dvojicu bodov vypocitam produkt ich hodnot a pripoctem k sume
            #------------------------------------------------------------------
            for i in range(n):

                #--------------------------------------------------------------
                # Pouzijem modularnu algebru
                #--------------------------------------------------------------
                iPos =  i        % n
                jPos = (i + tau) % n

                iVal = inPoints[iPos].val(valKey=inKey)
                jVal = inPoints[jPos].val(valKey=inKey)

                #--------------------------------------------------------------
                # Akumulujem produkt hodnot bodov do sumy
                #--------------------------------------------------------------
                suma += (iVal * jVal)

            #------------------------------------------------------------------
            # Normujem sumu podla poctu bodov a nastavim hodnotu auto-korelacie pre tau
            #------------------------------------------------------------------
            outData.pointByPos(tau).set(pos={'x': tau * self.dTime}, vals={'ac': (suma/n) })
            inPoints[tau].setVal(outKey, (suma/n) )

        #----------------------------------------------------------------------
        # Posledny bod nastavim na 0
        #----------------------------------------------------------------------

        #----------------------------------------------------------------------
        logger.info(f"{self.param['name']['value']}.autoCorr: Done")

    #--------------------------------------------------------------------------
    def APC(self, inKey:str, outKey:str, params:dict, outData:'InfoData') -> int|None:
        """Compute auto-phase-correlation of states for each phase.
        - inKey  : Key of the value to be read by the method
        - outKey : Key of the value to be set by the method
        - params : Parameters for the method as dict
        - outData: InfoData to store output data
        Returns count of updated InfoPoints or None if initialization failed due to incompatible parameters or undefined ipType.
        """

        logger.info(f"{self.param['name']['value']}.autoPhaseCorr: {outData.param['name']['value']}[{outKey}] = <AutoPhaseCorr>({inKey}) with params {params}")

        #----------------------------------------------------------------------
        # Pripravim vystupny objekt outData
        #----------------------------------------------------------------------
        maxTau = params.get('maxTau', 32)
        maxPhs = maxTau - 1

        outData.setSchemaAxe( key='x'  , name='Tau time'  )
        outData.setSchemaAxe( key='y'  , name='Phase time')
        outData.setSchemaVal( key='apc', name=f'APC({self.valNameByKey(inKey)})' )

        outData.init( cnts=(maxTau+1, maxPhs+1) )

        #----------------------------------------------------------------------
        # Ziskam pracovny zoznam InfoPoints na aplikovanie metody (subData)
        #----------------------------------------------------------------------
        inPoints = self.actList
        n = len(inPoints)

        #----------------------------------------------------------------------
        # Prejdem tau od 0 po maxTau
        #----------------------------------------------------------------------
        for tau in range(maxTau+1):

            #------------------------------------------------------------------
            # Mozne fazy su od 0 po tau-1, avsak minimalne existuje jedna faza = 0
            #------------------------------------------------------------------
            phases = max(1, tau-1)

            #------------------------------------------------------------------
            # Prejdem vsetky mozne fazy
            #------------------------------------------------------------------
            for phs in range(phases):

                suma = 0
                cnt  = 0

                #--------------------------------------------------------------
                # Pre kazdu dvojicu bodov vypocitam produkt ich hodnot a pripoctem k sume
                #--------------------------------------------------------------
                for i in range(n):

                    #----------------------------------------------------------
                    # Urcim pozicie dvojice bodov (i, i+tau) s fazou phs
                    #----------------------------------------------------------
                    iPos = phs + (i * tau)
                    jPos = iPos + tau

                    #----------------------------------------------------------
                    # Pouzijem modularnu algebru
                    #----------------------------------------------------------
                    iPos = iPos % n
                    jPos = jPos % n

                    #----------------------------------------------------------
                    # Ziskam hodnoty bodov
                    #----------------------------------------------------------
                    iVal = inPoints[iPos].val(valKey=inKey)
                    jVal = inPoints[jPos].val(valKey=inKey)

                    #----------------------------------------------------------
                    # Akumulujem produkt hodnot bodov do sumy
                    #----------------------------------------------------------
                    suma += (iVal * jVal)
                    cnt  += 1

                #--------------------------------------------------------------
                # Normujem sumu podla poctu produktov
                #--------------------------------------------------------------
                outData.pointByIdxs((tau, phs)).setVal(outKey, (suma/cnt) )

        #----------------------------------------------------------------------
        # Posledny bod nastavim na 0
        #----------------------------------------------------------------------

        #----------------------------------------------------------------------
        logger.info(f"{self.param['name']['value']}.autoPhaseCorr: Done")

    #--------------------------------------------------------------------------
    def RFT(self, inKey:str, outKey:str, params:dict, outData:'InfoData') -> int|None:
        """Compute Fast Fourier transform of real states in subdata.
        - inKey  : Key of the value to be read by the method
        - outKey : Key of the value to be set by the method
        - params : Parameters for the method as dict
        -- 'rad' : radix level for FFT e.g. size = 2^rad (default 0 for dynamic rad)
        - outData: InfoData to store output data
        """

        logger.info(f"{self.param['name']['value']}.RFT: {outData.param['name']['value']}[{outKey}] = <RFT>({inKey}) with params {params}")

        #----------------------------------------------------------------------
        # Ziskam pracovny zoznam InfoPoints na aplikovanie metody (subData)
        #----------------------------------------------------------------------
        points = self.actList
        n = len(points)

        vec = [0.0] * n
        for i in range(n):
            vec[i] = points[i].val(valKey='s')

        #----------------------------------------------------------------------
        # Ak je rad == 0, tak nastavim rad na najvacsiu mocninu dvojky mensiu ako n
        #----------------------------------------------------------------------
        rad  = params.get('rad', 0 )
        if rad == 0:  rad = int(cmath.log(n, 2).real)

        #----------------------------------------------------------------------
        # Inicializujem okno a skontrolujem vykonatelnost
        #----------------------------------------------------------------------
        size  = 1 << rad
        resid = n - size
        start = 0
        fft   = [0+0j] * size  # Initialize FFT output vector with complex zeros

        if resid < 0:
            logger.error(f"{self.param['name']['value']}.RFT: Not enough points for FFT (n={n}, rad={rad}, size={size})")
            return

        logger.info(f"{self.param['name']['value']}.RFT: rad set to {rad}, size = {size}")

        #----------------------------------------------------------------------
        # Posuvam okno vec[] s dlzkou size o krok step az kym reziduum nebude mensie ako 16
        #----------------------------------------------------------------------
        while resid >= 16:

            #------------------------------------------------------------------
            # Ak je reziduum > 0, tak mozem vykonat FFT pre okno vec[start:start+size]
            #------------------------------------------------------------------
            if resid > 0:
                logger.info(f"{self.param['name']['value']}.RFT: FFT window start={start}, stop={size}, resid={resid}")

                #--------------------------------------------------------------
                # Vytvorim vektor fft pre FFT vysledky a zavolam FFT
                #--------------------------------------------------------------
                fftLocal = [0+0j] * size
                self._FFT( vec[start:start+size], fftLocal, rad )

                #--------------------------------------------------------------
                # Pripocitam fftLocal do fft pre indexy, ktore boli aktualizovane.
                #--------------------------------------------------------------
                for i in range(size):
                    fft[i] += fftLocal[i]

                #--------------------------------------------------------------
                # Posuniem okno o krok size a aktualizujem reziduum
                #--------------------------------------------------------------
                start += size
                resid -= size

            else:
                #--------------------------------------------------------------
                # Ak je reziduum < 0, znizim rad o 1 a skusim znova
                #--------------------------------------------------------------
                #rad  -= 1
                #size  = 1 << rad
                resid = n - size

        #----------------------------------------------------------------------
        # Ak je reziduum > 0, vykonam FFT pre celu zvysnu cast
        #----------------------------------------------------------------------
        if resid > 0:
            fftLocal = [0+0j] * size
            self._FFT( vec[start:start+size] + [0]*(size-resid), fftLocal, rad )
            for i in range(size):
                fft[i] += fftLocal[i]

        #----------------------------------------------------------------------
        # Nastavim vysledky do subdata listu
        #----------------------------------------------------------------------
        for i in range(n):
            points[i].setVal(outKey, abs(fft[i]))

        logger.info(f"{self.param['name']['value']}.RFT: {outData.param['name']['value']}[{outKey}] = <RFT>({inKey}) Done")

    #--------------------------------------------------------------------------
    def rndBool(self, inKey:str, outKey:str, params:dict, outData:'InfoData') -> int|None:
        """Clear all model and set state as random Boolean values.
        """

        logger.info(f"{self.param['name']['value']}.rndBool: {outData.param['name']['value']}[{outKey}] = <RFT>({inKey}) with params {params}")
        pts = 0

        self.clearPoints(defs={outKey: False})
        self.actSubData( {'e': 0} )
        pts = self.applyDataMethod(methodKey='Random bit', valueKey=outKey, params=params)
        self.actSubData()

        logger.info(f"{self.param['name']['value']}.rndBool: {pts} InfoPoints was set to random Boolean values for key '{outKey}'")

    #==========================================================================
    # Internal tools
    #--------------------------------------------------------------------------
    def _FFT( self, vec:list, fft:list[complex], rad:int, base:list[complex]|None=None, depth:int=0 ):
        """Compute Fast Fourier transform for list of real values in vector `vec`
        Cooley-Tukey FFT algorithm (odd-even decomposition).

        Parameters:
        - vec: input real values
        - fft: output complex Fourier coefficients (modified in-place)
        - rad: current radix level; size = 2^rad
        - base: base vector of twiddle factors z = e^(-i*2*pi*k/size) (created at depth=0)
        - depth: recursion depth (0 == top level where initialization happens)

        Returns:
        - fft: modified in-place with computed Fourier coefficients
        - index k of fft corresponds to frequency bin:
        -- for k = 0 → DC zložka (signal average, frequency = 0)
        -- for k = 1..size/2-1 → positive frequencies
        -- for k = size/2 → Nyquist frequency (if size is even)
        -- f(k) = k * (sampling_frequency / size) for k in [0, size/2]
        """

        if depth == 0: logger.info (f"{self.param['name']['value']}._FFT: Computing FFT with rad={rad}")
        else         : logger.debug(f"{self.param['name']['value']}._FFT: Recursion depth={depth}, rad={rad}")

        size  = 1 << rad       # 2^rad - FFT resolution at top level
        nasob = 1 << depth     # 2^depth - data stride (sample step) at current recursion level

        #----------------------------------------------------------------------
        # Initialize at top level (depth == 0)
        #----------------------------------------------------------------------
        if depth == 0:
            # Mutate fft in-place: clear and initialize with zeros
            fft.clear()
            fft.extend([0+0j] * size)

            # Create and initialize base vector with twiddle factors
            # base[k] = e^(-i*2*pi*k/size) for k=0..size/2-1
            # base[k+size/2] = -base[k] (symmetry: reduces computation)
            base = [0+0j] * size
            logger.debug(f"{self.param['name']['value']}._FFT: initialize twiddle factors (size={size})")

            theta = 2 * cmath.pi / size
            half = size // 2

            # First half: e^(-i*theta*k)
            for i in range(half):
                base[i] = cmath.exp(complex(0, -i * theta))

            # Second half: -base[k] for k in [0, half-1]
            # This exploits: e^(-i*theta*(half+k)) = -e^(-i*theta*k)
            for i in range(half, size):
                base[i] = -base[i - half]

        #----------------------------------------------------------------------
        # Base case: rad <= 1 (single 2-point FFT)
        # Computes: fft[k] = sum_{n=0,2,4,...} vec[n*nasob] * base[k*n % size]
        #----------------------------------------------------------------------
        if rad <= 1:
            logger.debug(f"{self.param['name']['value']}._FFT: base case FFT (rad={rad}, depth={depth}, size=2)")

            # Two-point FFT:
            # fft[0] = vec[0]*base[0] + vec[nasob]*base[0] = (vec[0] + vec[nasob]) * 1
            # fft[1] = vec[0]*base[0] + vec[nasob]*base[nasob] = vec[0] - vec[nasob] (since base[nasob]==-base[0])
            fft[0] = vec[0] * base[0] + vec[nasob] * base[0]
            fft[1] = vec[0] * base[0] + vec[nasob] * base[nasob]

            # Replicate results to fill the FFT array
            # At maximum frequency resolution, pattern repeats
            for i in range(2, len(fft), 2):
                fft[i] = fft[0]
                if i + 1 < len(fft):
                    fft[i + 1] = fft[1]

        else:
            # Recursive case: combine even (from lower recursion) and odd indices
            self._FFT(vec, fft, rad - 1, base, depth + 1)
            logger.debug(f"{self.param['name']['value']}._FFT: merging level {rad} (depth={depth})")

            # Butterfly operation: combine even-indexed terms (already in fft)
            # with odd-indexed terms (computed below)
            border = size
            if depth == 0:
                border //= 2  # FFT symmetry at top level

            # For each output frequency bin i in [0, border):
            # fft[i + k*size] += sum of odd-indexed input terms
            # This implements: X[k] = sum_{n even} + W^k * sum_{n odd}
            for i in range(border):
                z = 0 + 0j
                i_nas = i * nasob

                # Sum contributions from odd input indices (1, 3, 5, ...)
                # at stride nasob: vec[nasob], vec[3*nasob], vec[5*nasob], ...
                for j in range(1, size, 2):
                    idx = j * nasob
                    # Twiddle factor: base[(i_nas * j) % size]
                    # = e^(-i*2*pi*i*j/size) at this recursion level
                    base_idx = (i_nas * j) % len(base)
                    z += vec[idx] * base[base_idx]

                # Distribute combined result across all k such that k ≡ i (mod border)
                p = i
                while p < len(fft):
                    fft[p] += z
                    p += size

        #----------------------------------------------------------------------
        if depth == 0:
            logger.info(f"{self.param['name']['value']}._FFT: FFT computation complete (size={size})")

    #--------------------------------------------------------------------------

    #==========================================================================
    # Persistency methods
    #--------------------------------------------------------------------------

#==============================================================================
# Inicializacia modulu
#------------------------------------------------------------------------------
print(f"ISeries ver {_VER}")

if __name__ == '__main__':

    logger.info("Testing ISeries class")

    #--------------------------------------------------------------------------
    # Test of the ISeries class
    #--------------------------------------------------------------------------
    imat = ISeries(name='imatTest')

#==============================================================================
#                              END OF FILE
#------------------------------------------------------------------------------
